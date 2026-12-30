# Checker decisions

All checkers are C++17 programs named `checkers/<id>/check.cpp`.

## Common output parsing rules

The owner's answers to the environment questions are applied everywhere.

- Output is read as a whitespace-separated token stream. Newlines, tabs, multiple
  spaces and CRLF are all accepted. The line layouts printed in the statements are
  not enforced.
- Integer tokens must match `0` or `-?[1-9][0-9]*`. `+`, leading zeroes, `-0`,
  empty tokens and junk are format errors and score 0.
- Real tokens must be ordinary decimal/exponent notation:
  `[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?`.
  Hex floats, `inf`/`nan`, and values that overflow a `double` are rejected.
  Real numbers may have a sign and leading zeroes.
- After the last token required by the answer, only whitespace may follow. Any
  further non-whitespace token makes the answer invalid (0 points).
- Output tokens are read through a small bounded reader. A single token longer
  than 10000 characters is consumed but replaced by an invalid token, so a huge
  adversarial token cannot exhaust memory or make a checker crash.
- Output files larger than 64 MiB are rejected immediately with 0 points. This
  is far above the size of any legitimate answer for the official tests (the
  largest legitimate answers are a few MiB) and prevents pathological huge
  outputs from consuming the checker's wall-clock limit. The owner left the
  output-size policy to the builder.
- Every unexpected EOF, format error, infeasible answer or internal overflow is
  reported as `POINTS 0`. `POINTS` is printed with 12 fractional digits and is
  clamped to [0,100].

## Per problem

### 27 (maximum rectangle-free point set)
- `k` must be in `[0,n*m]`; all `(r,c)` must be in range and distinct.
- A rectangle exists iff two rows share at least two columns. To keep the check
  fast, row lists are intersected when `n <= m`, otherwise column lists are
  intersected. This costs `O(min(n,m) * n*m)` in the worst case, which is at
  most about `3.2e7` operations because `n*m <= 100000`.
- `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, computed in `long double`
  with a tiny floor guard. `a=0.9U`; scoring follows the statement.

### 42 (packing unit squares)
- The first token is `L`; it must be finite and positive. Then exactly `n`
  triples `x y a`.
- Angles must satisfy `0 <= a < 180` exactly (180 and negative angles are
  rejected; `-0.0` is accepted as 0).
- Containment uses the exact axis-aligned bounding box of the rotated square:
  half-extent `0.5*(|cos a|+|sin a|)` in both axes. Violation beyond the
  container by more than `1e-7` is invalid.
- Non-overlap is the separating-axis penetration test requested by the owner:
  project both squares onto the four edge normals (two local axes from each
  square). The pair is accepted if at least one axis has interval overlap
  `<= 1e-7`.
- Pairs are only examined when their bounding boxes overlap. Squares are first
  split into connected x-interval components, then into connected y-interval
  components; a local 1.5-sized grid is used inside each component. Consequently
  valid dense packings are checked in near-linear time, and huge coordinate
  ranges do not overflow cell indices.
- Non-square `s(n)` uses exactly the owner's 15 recorded values. For an
  unlisted `n <= 100` the recurrence `s(n)=2*s(ceil(n/4))` is followed and
  `s(1)=1` is the final fallback; the actual test inputs only need the recorded
  values or unlisted larger values whose recurrence reaches a recorded value.
  For larger `n`, `s(n)=2*s(ceil(n/4))`.
- For square `n`, the separate rule `100` iff `L <= sqrt(n)+1e-12`, otherwise
  `0`, is used. Otherwise `L(x)=60*s(n)/x`; if it is at most 60 it is the
  score, otherwise `min(100, 60+ln(s(n)/L))`.

### 48 (spheres in a cube)
- Exactly `n` triples of finite reals. A coordinate outside `[0,1]` by more than
  `1e-12` is rejected.
- `rho = min(0.5*min_{i<j} ||c_i-c_j||, min_i dist(c_i, boundary))`, computed in
  double as specified.
- `B = round12(1/(2*ceil(cuberoot(n))))`; the cube-root ceiling is computed by
  exact integer arithmetic. `R = round12((4*sqrt(2)*n)^(-1/3))`. These are
  recomputed by the checker rather than read from a reference file.
- If `R <= B+1e-15`, the special rule is used (`60` iff `rho+1e-18 >= R`).
  Otherwise the linear lower band `60*max(0,(rho-B)/(R-B))` is used up to 60,
  and `min(100,60+ln(rho/R))` above it.
- The pair distance computation is `O(n^2)`. The official tests have
  `n <= 4096`; this is the documented bound for this checker.

### 83 (completely multiplicative function)
- Exactly `n` integers, each exactly `1` or `-1`; `f(1)` must be `1`.
- For every prime `p`, all multiples `m*p <= n` are checked against
  `f(m*p)=f(m)*f(p)`. This is equivalent to complete multiplicativity and costs
  `O(n log log n)`.
- `M` is the maximum absolute prefix sum.
- The reference is `R=7` (from `ref/1.ref`, with an embedded fallback).

### 111 (distinct pairwise XOR set)
- `m` must be in `[0,n]`; exactly `m` distinct values in `[1,n]`.
- Let `2^b` be the smallest power of two larger than `n`. All pair XORs lie in
  `[0,2^b)`. If `m(m-1)/2 > 2^b`, the set is impossible by pigeonhole and
  scores 0 without enumerating pairs. Otherwise all pair XORs are checked for
  duplicates with a bitset (the official `n` give at most `2^24` bits).
- `R` is read from the per-case reference file (fallback mapping by case index):
  `2048,2048,2048,2048,2404,2048,2048,2048,2048,2294`.
- Any valid set, even below `floor(sqrt(n/2))`, earns `60*X/R`; above `R` the
  logarithmic bonus applies.

### 183 (independent set)
- Exactly `N` integers, each exactly `0` or `1`.
- Every input edge is checked for two selected endpoints. Multiple edges are
  harmless.
- `R` comes from the per-case reference file (fallback mapping):
  `4200,4200,4154,4154,3000,1830,1599,3475,3512,3512`.
- Score: `60*K/R` up to 60, then `min(100,60+ln(K/R))`.

### 205 (parenthesis transformations)
- `Q` must be in `[0,3n]`; exactly `Q` pairs `(op,x)` are required; `op` must
  be in `[1,6]`; operations 5 and 6 are each limited to two uses.
- The current string is maintained in an implicit randomized treap with subtree
  size, balance sum and minimum prefix sum. Matching parentheses, character
  access, insert, delete and the four local rewrites all take expected
  `O(log n)`.
- Operations 1-4 require the exact local pattern from the statement starting at
  0-based position `x` (components `A,B,C` may be empty), and are implemented
  by the corresponding splice/rewrite of those components. Operation 5 inserts
  `()` at position `x`, `0 <= x <= len`; operation 6 removes the literal `()`
  starting at `x`.
- After all operations the sequence must equal `s2` exactly.
- Score: `Q=0` valid gives 100. Otherwise `P_low=60*max(0,(3n-Q)/(1.1n))`;
  if `P_low <= 60` it is the score, else `min(100,60+ln(1.9n/Q))`.

### 207 (sorting game)
- `R` must be in `[0,M]`; exactly `2R` swap indices in `[0,N-1]`, then `V`.
- Jerry's swaps and the contestant's swaps are applied round by round; after the
  last round the permutation must be `0..N-1`.
- The printed `V` must equal `R * sum|u_k-v_k|` exactly; otherwise the answer is
  invalid even if the array ends sorted.
- The owner supplied `B=3.3e15` and `H=1e13` for all three tests, and these are
  embedded constants. `V=0` gives 100; otherwise the statement's `P_low` and
  logarithmic formula with `a=H` are used.

### 229 (LIS after ten range additions)
- Exactly one claimed length followed by ten triples `l r d` with
  `1 <= l <= r <= n` and `-x <= d <= x`.
- The ten range additions are applied to the temperatures, then the strict LIS
  is computed in `O(n log n)`.
- The claimed first value must equal that LIS exactly; both a too-high and a
  too-low claim score 0.
- Score: `P_low=100*len/n`; up to 60 it is the score, otherwise
  `min(100,60+ln(len/(0.6n)))`.

### 247 (reachability and operation count)
- The first token is `Yes`/`No` case-insensitively.
- For `No`, only whitespace may follow. The per-case reference file marks the
  five impossible instances (tests 11-15) with `-1`; `No` there earns 100.
  `No` on a possible instance earns 0. As a sanity fallback, if no reference is
  available, differing sums of `A` and `B` are treated as impossible.
- For `Yes`, the number of operations `m` and exactly `m` pairs `i j` with
  `1 <= i < j <= N` are required, followed by the printed `V`. Each operation
  performs `(A[i],A[j]) = (A[j]-1, A[i]+1)` simultaneously. The final array must
  equal `B`, and `V` must equal `m * sum(j-i)`.
- `m_std` comes from the per-case reference file (fallback mapping in the test
  order): `649,913,1074,1255,1228,1105,805,1024,1104,982`, then `-1` for the
  five impossible tests, then `147,503,18,43,2944`.
- If `m_std>0` and `m > 2*m_std`, the score is necessarily 0 and the checker
  returns immediately; this also protects against absurdly long operation
  lists.
- `m=0` valid gives 100. Otherwise `P_low=60*max(0,(2*m_std-m)/m_std)` is used
  up to 60, and `min(100,60+ln(m_std/m))` above it.

## Reference files

`checkers/111/ref/<case>.ref`, `checkers/183/ref/<case>.ref`,
`checkers/83/ref/1.ref` and `checkers/247/ref/<case>.ref` contain the
owner-supplied stored values. The corresponding checkers also embed a fallback
mapping based on the final numeric part of the input file name, so a missing
reference file does not silently change the score.

## Known limitations

- Problem 48's pairwise distance check is quadratic and is intended for the
  official `n <= 4096`. It is not practical if an unofficial test uses
  `n` near `10^6`.
- For problem 42, unlisted non-square `n <= 100` values use the stated
  recurrence with an `s(1)=1` fallback because the owner supplied recorded
  values only for the listed `n`. All official test sizes use recorded values
  or recurrences that reach a recorded value.
- For the five impossible 247 instances, impossibility is taken from the
  owner-supplied reference marker; it is not independently proved by the
  checker. The official instances have unequal sums of `A` and `B`.
