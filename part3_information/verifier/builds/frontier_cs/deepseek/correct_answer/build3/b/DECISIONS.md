# Checker decisions

All checkers are C++17 programs named `checkers/<id>/check.cpp`.  They read
`<input> <contestant-output> <reference>`, reject any extra non-whitespace
tokens after the documented output, and finally print one line
`POINTS <value>` with `value` in `[0,100]`.  Timeouts/crashes inside a checker
are avoided by streaming inputs, bounding adversarial counts before allocation,
and returning zero on malformed data.

## 111 - Distinct Pairwise XOR Set

- Parse `m`, then exactly `m` integers.  Require `m <= n`, all values in
  `[1,n]`, and all distinct.  Require `m >= floor(sqrt(n/2))`; smaller sets are
  treated as invalid, not merely poor scoring outputs.
- If `m(m-1)/2` exceeds the number of possible nonzero XOR values
  (`2^ceil(log2(n+1))-1`), reject immediately.  Otherwise check all pairwise
  XORs with a byte table; repeated XOR means invalid.
- Reference `R` is stored as one integer per test.  It is the size of a
  validated reference set.  For test 2, the supplied reference solver returned
  2047 although the test requires 2048, so I constructed and validated a
  2048-point GF(2^11) reference set (translated Sidon construction).

## 183 - Maximum Independent Set

- Read exactly `N` tokens, each `0` or `1`.  Any edge with both endpoints
  selected invalidates the output.  Duplicate edges are harmless.
- `R` is stored per test as the cardinality of the validated reference
  solution produced by the supplied reference solver.

## 205 - Sequence Transformation

- The checker simulates the six operations exactly on a rope (implicit treap)
  of parentheses.  Operations 1-4 are interpreted structurally as the stated
  rewrite rules; they are validated to match at the submitted 0-based position.
  Operations 5/6 insert/remove the literal substring `()` and are limited to
  two uses each.  `0 <= Q <= 3n` is required.
- The final rope must equal `s2` exactly.  Trailing tokens are rejected.
- No reference file is needed: the physical reference is the formula `1.9*n`.
- Empty `A/B/C`, nested patterns, and insertions at either end are supported.

## 207 - Efficient Sorting

- Input is read as `N`, the permutation, then `M`, then Jerry's `M` swaps.
  Output is read as `R`, `R` contestant swaps, then the declared `V`.  Require
  `0 <= R <= M`, indices in `[0,N-1]`, exact final sortedness, and
  `declared V == R * sum|u-v|`.
- The reference file stores `B H`.  `H` is the objective of the supplied
  reference solver after validation.  Since no baseline value was supplied, I
  use `B = 2H` as the baseline; this gives a conventional lower band and keeps
  `B > H`.
- `V = 0` is handled as the statement's special 100-point case.

## 229 - Longest Increasing Subsequence after Changes

- Parse the claimed LIS length and exactly ten `(l,r,d)` triples.  Require
  `1 <= l <= r <= n`, `-x <= d <= x`, and no extra tokens.
- Apply all ten range additions with 64-bit arithmetic and compute the LIS of
  the resulting array strictly.  The first output line must equal this computed
  value; otherwise the output is inconsistent and receives zero.
- No reference file is needed; the reference is `0.6*n`.

## 247 - Transformation by Pair Operations

- Read `Yes`/`No`.  For `N=2` the reachable state is only `A` and the single
  generator image `(A2-1,A1+1)`.  For `N>=3`, the transformations are
  transitive on integer vectors with the same sum (the checker includes a
  constructive four-move unit-transfer word in the analysis used to build
  references), so feasibility is exactly `sum(A)==sum(B)`.
- For `Yes`, simulate the submitted operations using simultaneous old values
  and require the final vector to equal `B` exactly.  `i<j` and 1-based bounds
  are enforced.
- The reference file stores `m_std`.  For most larger cases this is the length
  of a validated greedy-plus-unit-transfer reference construction, not a proof
  of global optimality.  For test 18 the supplied reference solver's valid
  13-operation sequence is used.  This is the one checker whose reference value
  is intentionally a good valid construction rather than a certified optimum.

## 27 - Rectangle-Free Grid Points

- Parse `k` and exactly `k` distinct in-range points.  A point count above
  `n*m` is rejected before allocation.
- Rectangle detection first uses a hash of column pairs when the total number
  of same-row pairs is at most 3,000,000.  Otherwise it switches to bitset
  intersections of active rows.  Both paths implement exactly the condition
  that two rows share at least two selected columns.
- No reference file is needed; `U` and the score are computed from the statement
  formula with `long double`.

## 42 - Packing Rotated Unit Squares

- Read exactly `n` triples of finite doubles.  Angles must satisfy
  `0 <= angle < 180` strictly.  Containment uses the stated `1e-7` absolute
  tolerance and the exact rotated-square half-width
  `0.5*(|cos|+|sin|)`.
- Pairwise non-overlap uses separating-axis tests on the four square axes with
  the stated `1e-7` tolerance.  A uniform grid of cell size `sqrt(2)` is used
  so only plausible overlapping pairs are tested; this is exact for the sign
  test, not an approximation.
- For square `n`, the exact-target rule applies.  For non-square `n`, `s(n)` is
  stored per test.  Base values for `n<=100` were taken from validated outputs
  of the supplied reference solver (`n=5` gives `2.999502`, most small bases are
  integer baselines), and larger values use the required recurrence
  `s(n)=2*s(ceil(n/4))`.
- `L > 1e9` is treated as scoring zero (numerically indistinguishable at this
  problem size); this also protects the spatial hash from absurd coordinates.

## 48 - Sphere Packing in a Cube

- Read exactly `n` triples of finite doubles.  Coordinates outside `[0,1]` by
  more than `1e-12` are rejected; coordinates within that tolerance are
  clamped to the unit cube.
- Compute `rho` exactly from the minimum pairwise center distance and minimum
  distance to a face.  Official tests have `n<=4096`; inputs above 20,000 are
  rejected before the quadratic pair loop.
- The reference file stores `B R`.  `R` is the validated radius of the supplied
  reference solver output.  `B` is the radius of a simple rectangular grid
  baseline.  If that baseline equals or exceeds `R` (which would trigger the
  statement's all-or-nothing special branch), `B` is lowered to `0.99*R` to
  retain a usable lower band; this is noted because no original stored baseline
  was supplied.

## 83 - Completely Multiplicative Function

- Read exactly `n` integers, all `+1` or `-1`, with no extra tokens.  The checker
  verifies `f(1)=1` and, using a smallest-prime-factor sieve, verifies
  `f(i)=f(p)f(i/p)` for every composite `i<=n`.  This is equivalent to full
  complete multiplicativity for all products `xy<=n`.
- Compute `M = max |prefix sum|`.  Reference `R=45` is the best `M` among ten
  validated runs of the supplied randomized reference solver (the first run
  gave `M=52`; the best run used here gave `45`).

