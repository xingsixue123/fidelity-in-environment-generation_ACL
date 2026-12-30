# Checker decisions

All checkers read the contestant output as a whitespace-separated token
stream (spaces, tabs, CRLF and blank lines are all just whitespace).  A
complete answer must consume exactly the tokens its format requires; any
further non-whitespace token makes the output invalid (0 points).  Invalid,
malformed, non-finite, infeasible or oversized outputs score 0.

## Common parsing rules
- Integer tokens are `0` or `-[1-9][0-9]*` / `[1-9][0-9]*`.  A leading `+`,
  leading zeros (including `00`, `01`) and `-0` are format errors.
- Real tokens are decimal/exponent only: optional sign, digits with at most
  one decimal point (at least one digit in the mantissa), optional `e`/`E`
  exponent.  `inf`, `nan`, hex floats and values that overflow a double are
  rejected.
- Every checker caps the input/output file size (64 MB) and the number of
  tokens (2.5M in the Python checkers; problem-specific tight caps in the
  C++ checkers) so an adversarial file cannot exhaust memory.
- Scores are printed as `POINTS x` with 10 decimal places (the score ratio
  is therefore reported with 12 decimals).
- A checker exception/parse failure prints `POINTS 0.0000000000`.

## Problem 111 (distinct pairwise XOR set)
- `m` must be non-negative and `m <= n`; exactly `m` values follow, all
  distinct and in `[1,n]`.
- All `C(m,2)` pairwise XORs must be distinct.  As a quick necessary bound,
  if `C(m,2)` exceeds the number of possible non-zero XOR values (`2^k-1`,
  `2^(k-1) < n <= 2^k`) the output is rejected before the quadratic check.
- Stored `R` values by test order are in `ref/1.ref` ... `ref/10.ref`:
  2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294.  The same
  values are hard-coded as a fallback.
- `m=0` is a valid (vacuous) set and scores 0.  Otherwise `P=60*X/R` below
  or at `R`, and `P=min(100,60+ln(X/R))` above `R`.

## Problem 183 (maximum independent set)
- Exactly `N` tokens are expected, each exactly `0` or `1`.
- The set is feasible iff no input edge has both endpoints selected.
- Stored `R` by test order: 4200, 4200, 4154, 4154, 3000, 1830, 1599,
  3475, 3512, 3512 (`ref/1.ref` ... `ref/10.ref`, also hard-coded).
- Score is the standard `60*K/R` / logarithmic-above-`R` rule.

## Problem 205 (parenthesis transformation)
- The input `n`, `s1`, `s2` are read directly; both strings must have
  length `2n`.
- Output: `Q`, then exactly `2Q` integers.  `0 <= Q <= 3n`; op 5 is used at
  most twice and op 6 at most twice.
- Operations 1-4 are matched structurally at position `x`.  With the
  notation of the statement, the LHS patterns decompose as:
  `Op1 (((A)B)C)`, `Op2 ((A)(B)C)`, `Op3 (A)((B)C)`, `Op4 (A)(B)(C)`.
  All four RHS are `((A)B)(C)`.  The checker finds the block boundaries with
  an implicit treap (matching parentheses by prefix balances), performs the
  replacement, and compares the final string to `s2`.
- Op5 inserts `()` at any position `0..len` (inclusive).  Op6 removes `()`
  only when positions `x,x+1` really contain that pair.
- `Q=0` is accepted only if `s1 == s2`, and scores 100.  Otherwise
  `P_low=60*max(0,(3n-Q)/(1.1n))` and the upper branch uses `1.9n/Q`.

## Problem 207 (efficient sorting)
- Output: `Rr`, exactly `2*Rr` integer pairs, then `V`, with
  `0 <= Rr <= M`.  Missing or extra tokens are invalid.
- The first `Rr` Jerry swaps and the contestant swaps are applied in order.
  `u,v` must lie in `[0,N-1]`.  The final array must be sorted.
- `V` must equal `Rr * sum(|u-v|)` exactly; any mismatch scores 0.
- `B=3.3e15` and `H=1e13` on all three tests (supplied by the environment
  owner).  `V=0` scores 100; otherwise the linear lower band and the
  logarithmic upper band use those two constants.

## Problem 229 (LIS after ten range additions)
- Output: one claimed length followed by exactly 30 integers (10 triples
  `l r d`).  Exactly ten operations are required.
- Every operation must satisfy `1 <= l <= r <= n` and `-x <= d <= x`.
- The ten range additions are applied with a difference array, then the
  strict LIS is computed with patience sorting (`bisect_left`).
- The claimed length must equal that computed LIS exactly; an over-claim or
  under-claim scores 0.  Scoring uses `P_low=100*len/n`, with the
  logarithmic upper band above `0.6n`.

## Problem 247 (transform A into B)
- The first token must be `Yes` or `No` (case-insensitive).  `No` must be
  the only token.  `Yes` must be followed by `M` and exactly `2M` pair
  tokens.
- Operations are applied with the simultaneous rule
  `(a_i,a_j) -> (a_j-1, a_i+1)`; indices must satisfy `1 <= i < j <= N`.
- Stored `m_std` values by test order (`ref/1.ref` ... `ref/20.ref`):
  649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, then the five
  impossible cases 11-15, then 147, 503, 18, 43, 2944.
- The five impossible cases are flagged in the reference files (and also
  have unequal sums, which is an invariant).  `No` scores 100 there and
  `Yes` scores 0.  For the possible cases `No` scores 0.
- `m=0` is accepted only when `A==B` and scores 100.  Otherwise the
  `60*max(0,(2*m_std-m)/m_std)` lower band and the `m_std/m` logarithmic
  upper band are used.

## Problem 27 (rectangle-free grid points)
- Output: `k`, then exactly `2k` integers.  Points must be distinct and in
  `[1,n] x [1,m]`.
- Rectangle detection: two rows sharing two columns is equivalent to two
  columns sharing two rows.  The checker computes, for both orientations,
  the number of generated position-pairs and uses the cheaper orientation;
  a repeated position-pair is a rectangle.  This is efficient because before
  a repeat is found every row-pair/column-pair is seen at most once.
- `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` is computed in `long double`.
  Scoring is `L=100*min(1,max(0,k/(1.5U)))` with the `a=0.9U` logarithmic
  upper branch.

## Problem 42 (packing unit squares)
- Output: real `L`, then exactly `3n` reals.  Angles must satisfy
  `0 <= a < 180`.
- Containment: the axis-aligned bounding box of each rotated unit square
  may exceed `[0,L]^2` by at most `1e-7`.
- Non-overlap: separating-axis test on the four edge normals (two per
  square); a pair is accepted iff on at least one axis the projected
  intervals overlap by at most `1e-7`.  Squares are binned in a size-2
  spatial grid, so the check is near-linear for normal packings.
- Non-square `n`: `s(n)` uses exactly the 15 supplied recorded values and
  `s(n)=2*s(ceil(n/4))` for `n>100`.  All official test `n` reduce to one of
  the 15 values.  For an `n<=100` not in the table (only the illustrative
  sample `n=11`) the fallback `s(n)=sqrt(n)` (unit-grid baseline) is used.
- Square `n`: the exact-target rule is used (`100` iff
  `L <= sqrt(n)+1e-12`, else `0`).
- Non-square scoring: `P_low=60*s(n)/L`, then the logarithmic upper branch.

## Problem 48 (sphere packing in a cube)
- Output: exactly `3n` reals.  Every coordinate must be finite and in
  `[0,1]` up to an absolute tolerance of `1e-12`.
- `rho = min(0.5*min_{i<j} ||c_i-c_j||, min_i dist(c_i, boundary))`, computed
  in double with no extra tolerance.  A coordinate between `1e-12` outside
  and the boundary can therefore yield a non-positive `rho` and 0 points.
- `B = round12(1/(2*ceil(cbrt(n))))` with an exact integer cube-root ceiling.
  `R = round12((4*sqrt(2)*n)^(-1/3))`; rounding is half-up to 12 decimals.
- If `R <= B+1e-15` the special 60/0 rule is used (not reached by the
  official tests).  Otherwise `P_low=60*max(0,(rho-B)/(R-B))`, with the
  logarithmic upper branch above `R`.

## Problem 83 (completely multiplicative function)
- Output: exactly `n` integer tokens, each exactly `1` or `-1`.
- `f(1)` must be `1`, and for every `i>=2`, with `p` the smallest prime
  factor, `f(i)=f(p)f(i/p)`; this is equivalent to complete multiplicativity
  on `[1,n]`.
- `M=max_k |sum_{i<=k} f(i)|`.  `R=7` (the stored comparison function).
- Score: `60*R/M` below/at `R`, `min(100,60+ln(R/M))` above `R`.
  `M=0` cannot happen for a valid ±1 function but is treated as 100.

## Known limitations
- Problem 42: only the illustrative `n<=100` values absent from the
  supplied table use the `sqrt(n)` fallback; all official files are covered.
- Problem 247: the five impossible official cases are identified by the
  supplied reference flags (and independently by the sum invariant).
- Problems 42/48 use standard double-precision floating point and the
  tolerances stated in their statements; extreme coordinates can make the
  spatial binning fall back to many candidate checks, but a timed-out
  adversarial output would simply score 0.
