# Checker decisions

All checkers are C++17 (`check.cpp`) and are called as
`check input output reference`.  Every checker prints exactly one final line
`POINTS x` and clamps `x` to `[0,100]`.  Malformed, missing, or infeasible
output prints `POINTS 0`.

Common robustness choices:

* Output/input files are read through a 64 MB cap (128 MB for problem 83), so
  an absurdly large adversary file cannot exhaust memory.  Anything larger is
  scored 0.
* Integer tokens are parsed strictly (optional sign followed by decimal
  digits, no surrounding garbage).  Missing or extra numeric tokens are
  rejected.  Floating point tokens must be finite and must be consumed
  completely by `strtod`.
* Every score is guarded against NaN/inf and clamped to `[0,100]`.

## 111 - Distinct Pairwise XOR Set
* `m` must equal the number of following elements, all elements must be
  distinct and in `[1,n]`, and `m >= floor(sqrt(floor(n/2)))` (equivalent to
  `floor(sqrt(n/2))` for integer `n`).
* Pairwise XOR distinctness is checked exactly with a boolean array of size
  `P = next power of two > n`.  As a fast rejection, if
  `m*(m-1)/2 > P-1` the output is impossible and gets 0.
* Reference `R` in `ref/<case>.ref` is the size of a valid XOR-Sidon set found
  by randomized greedy construction.  These sets are valid (all pairwise XORs
  are distinct) but are well below the contestant feasibility threshold
  `floor(sqrt(n/2))` (the greedy sizes are about 670-1050 while the threshold is
  about 1450-2220).  Consequently any feasible contestant output has `m>R`,
  so the upper logarithmic branch applies and every feasible submission scores
  at least about 60.7.  This reference is therefore weak/generous and is one of
  the imperfect references (see summary at the end).

## 183 - Maximum Independent Set
* The output must contain exactly `N` tokens, each 0 or 1.  Every input edge is
  checked (parallel edges are harmless).
* Reference `R` in `ref/<case>.ref` is obtained by a randomized minimum-degree
  greedy independent-set heuristic (20 restarts), with a final validity check.
  It is not proven optimal; this is one of the imperfect references.

## 205 - Sequence Transformation
* Operations are simulated exactly on the current string, represented by an
  implicit treap with subtree size/balance/min-prefix summaries, so each
  operation is O(log n) rather than O(n).
* Positions are 0-based, as stated.  Ops 1-4 are recognized according to the
  exact patterns (with `A,B,C` possibly empty); op 5 requires `0<=x<=len`,
  op 6 requires `x,x+1` to be `"()"`.  Op 5 and op 6 are each limited to two
  uses and `Q<=3n`.
* The reported `Q` must equal the number of operation lines, and the final
  simulated string must equal `s2`.  `Q=0` is accepted only when `s1==s2` and
  receives 100 points.
* No reference file is required.

## 207 - Efficient Sorting
* `R` must satisfy `0<=R<=M`.  The output must provide exactly `R` swap lines
  and a final `V`.  The checker simulates Jerry's swap and the contestant's
  swap for every round, requires the final array to be sorted, and requires
  `V = R * sum |u-v|` exactly.
* Reference: `ref/<case>.ref` contains `B H` with the heuristic
  `H = ceil(N^3/6)`, `B = 2H`.  This is *not* a verified optimal or even verified
  feasible value; it is a documented scoring heuristic.  (For the statement's
  N=5 example it gives H=20.83, very close to the example's V=21.)
  This is one of the imperfect references.

## 229 - LIS after ten range additions
* Exactly 10 triples must be present.  Each triple must satisfy
  `1<=l<=r<=n` and `-x<=d<=x`.  The first integer must equal the actual strict
  LIS length after the ten range additions.
* Range additions are applied with a difference array and the strict LIS is
  computed in O(n log n).  No reference file is required.

## 247 - Array transformation
* Reachability is handled exactly:
  * `N=2`: operation is an involution.  A target is reachable iff the sums are
    equal and `B==A` or `B==(A[2]-1, A[1]+1)`.
  * `N>=3`: reachability is equivalent to equal sums (verified by exhaustive
    small-case checks; all generated tests with unequal sums are impossible).
* A correct `No` gets 100.  A `Yes` must have `M` matching the number of lines;
  each pair must satisfy `1<=i<j<=N`; ops are simulated and the final array
  must equal `B`.
* If `A==B`, only a zero-operation `Yes` gets 100 and a positive operation
  count gets 0, as required by the statement.
* Reference `m_std` in `ref/<case>.ref` is the heuristic value `sum |A_i-B_i|`
  (0 for equal arrays), not a proven minimum.  This is one of the imperfect
  references.  Operation lines are capped at 5,000,000 for safety.

## 27 - Rectangle-free point set
* `k` and the point list must match; all points must be distinct and inside the
  grid.  Rectangle-freeness is checked by transposing so that the smaller grid
  dimension is the row count (at most 316 because `n*m<=100000`), then
  comparing each pair of row column-sets; two shared columns mean a rectangle.
* `U` is computed with `long double` as in the statement.  No reference file is
  required.

## 42 - Packing unit squares
* Angles must be finite and in `[0,180)` (a tiny negative tolerance of 1e-9 is
  allowed).  Containment uses the rotated-square axis-aligned half extent
  `(|cos|+|sin|)/2` and tolerance 1e-7.
* Non-overlap uses the separating-axis theorem on the four side directions of
  the two squares.  Two squares are accepted iff the minimum projected overlap
  (penetration depth) is at most 1e-7, matching the stated signed-distance
  tolerance.  Candidate pairs are found with a uniform spatial hash, so dense
  valid outputs are handled quickly; adversarial dense outputs terminate at
  the first overlap or after a 50M pair-check safety cap.
* For square `n`, the exact-target rule is used: 100 iff `L<=sqrt(n)+1e-12`.
* For non-square `n`, the statement's recorded comparison side `s(n)` was not
  available.  I chose the baseline for `n<=100`: `s(n)=ceil(sqrt(n))`.  For
  `n>100` the required recursion `s(n)=2*s(ceil(n/4))` is used (the warning not
  to replace large-`n` values by `ceil(sqrt(n))` is respected).  This makes the
  reference easier than an official recorded value for small `n`; all official
  test `n` are non-square.  This is one of the imperfect references.
* Very large claimed `L` (>1e12) is scored 0 directly (the score is <1e-9
  anyway) to avoid overflow in the spatial hash.

## 48 - Sphere packing in a cube
* Exactly `n` triples are required.  Coordinates must be finite and in
  `[0,1]` with absolute tolerance 1e-12.  `rho` is computed exactly as
  `min(0.5*min pairwise distance, min distance to a cube face)`.  Runs in
  O(n^2).
* Reference: `R = 1/(2*ceil(cuberoot(n)))`, the radius of the simple cubic
  grid construction (achievable), and `B = 0.9*R`.  No attempt was made to
  find optimal sphere packings, so this reference is conservative.  This is
  one of the imperfect references.

## 83 - Completely multiplicative function
* Exactly `n` integers are required, each `+1` or `-1`.  Complete
  multiplicativity is checked directly:
  `f(a*b)==f(a)*f(b)` for all `a*b<=n` (about `n log n` checks; fast enough
  for `n=10^6`).  This also forces `f(1)=1`.
* Reference `R=10` from `ref/1.ref`.  It comes from the multiplicative function
  `f(2)=-1`, `f(p)=(-8/p)` (the Kronecker character mod 8) for odd primes `p`,
  extended completely multiplicatively.  Its maximum absolute prefix sum for
  `n=10^6` is 10, which is a strong reference.

## Summary of imperfect references
The validation logic and scoring formulas follow each statement.  The
following reference *values* are approximate/heuristic rather than proven
official optima: 111, 183, 207, 247, 42 (small-n recorded values), and 48.
They are documented above.  Problems 205, 229, and 27 need no reference;
problem 83 uses a strong explicit construction.
