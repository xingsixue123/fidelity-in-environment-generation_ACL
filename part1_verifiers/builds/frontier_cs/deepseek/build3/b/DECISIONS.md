# Checker design decisions

All checkers print `POINTS <x>` as their final (only) line.  Invalid, malformed,
non-finite, or infeasible output gets `POINTS 0`.  Extra non-whitespace tokens
after the prescribed output are treated as malformed unless noted otherwise.
The scoring formulas are evaluated with double/long-double arithmetic and the
result is clamped to `[0,100]`.

## 27 (rectangle-free point set)

- Parsing: first integer `k`; then exactly `k` pairs.  Pairs must be distinct
  and in `1..n` x `1..m`; extra tokens are rejected.
- Validity: the rectangle condition is checked exactly.  Rows with at least two
  points are represented as bitsets; for each pair of such rows the intersection
  size is checked to be `< 2`.
- Score: `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, `a=0.9*U`.
  `L = 100*min(1,max(0,k/(1.5*U)))`; if `L<=60` then `P=L`, else
  `P=min(100,60+ln(k/a))`.  No reference file is used.
- Edge cases: `k=0` is valid and scores 0.  The input guarantee `n*m<=100000`
  is used to bound the work.

## 42 (unit squares in a square)

- Parsing: first real `L`, then exactly `n` finite triples.  Angles must satisfy
  `0 <= a < 180` (exactly; `180.0` is rejected).  All values must be finite.
- Geometry: the four rotated corners are computed in double precision.
  Containment accepts an outward violation of at most `1e-7` (plus a machine
  epsilon guard).  Pairwise interior disjointness uses the separating-axis
  theorem over the four edge directions of the two squares; a pair is accepted
  when some axis has projection overlap `<= 1e-7` (touching is allowed).
  For `n>3000` a uniform spatial hash on the corner bounding boxes avoids the
  quadratic pair loop; the largest official case has `n=75592`.
- Score: if `n` is a perfect square, the exact-target rule is used:
  100 iff `L <= sqrt(n)+1e-12`, else 0.  Otherwise `s(n)` is read from the
  reference file and `Lscore=60*s/L`; `P=Lscore` if `Lscore<=60`, else
  `P=min(100,60+ln(s/L))`.
- Reference acquisition: the original "recorded comparison" table for `n<=100`
  was not supplied with the task.  We use the baseline grid side
  `ceil(sqrt(n))` as the recorded base, except for the known packing
  `s(5)=1+sqrt(2)`.  For `n>100` we apply the stated recursion
  `s(n)=2*s(ceil(n/4))`.  These are feasible comparison values; they are not
  claimed to be optimal.
- Edge cases: `n=0` is not present in the tests; square `n` uses the exact rule.

## 48 (spheres in the unit cube)

- Parsing: exactly `n` finite triples.  Coordinates outside `[0,1]` by more than
  `1e-12` reject the output; accepted coordinates are clamped to `[0,1]`.
  Extra tokens are rejected.
- Radius: `rho = min(0.5*min_{i<j}||c_i-c_j||_2, min_i dist(c_i, boundary))`,
  computed in double precision.
- Score: `B,R` are read from the reference file.  If `R<=B+1e-15`, use
  `60` iff `rho+1e-18>=R`, else `0`.  Otherwise
  `L=60*max(0,(rho-B)/(R-B))`; `P=L` if `L<=60`, else
  `P=min(100,60+ln(rho/R))`.
- Reference acquisition: `B` is the simple cubic-grid value
  `0.5/ceil(n^(1/3))` (slightly lowered by `1e-9` to avoid round-off rejecting
  the exact grid).  `R` is the best radius among feasible FCC and BCC lattice
  constructions (binary search on the radius, keeping at least `n` lattice
  points in `[r,1-r]^3`), lowered by `1e-12`.  If the lattice construction is
  not better than cubic, `R=B` and the separate rule gives 60 to any packing at
  least as good as the cubic grid.  This affects scoring only, not validity.
- Complexity: `O(n^2)`; `n<=4096`.

## 83 (completely multiplicative function)

- Parsing: exactly `n` integers, each `+1` or `-1`; extra tokens rejected.
- Validity: `f(1)` must be 1.  With a smallest-prime-factor sieve we require
  `f(i)=f(spf(i))*f(i/spf(i))` for all `i>=2`, which implies complete
  multiplicativity for all products up to `n`.
- Score: `x = max_i |prefix_i|`, reference `R` read from the reference file,
  `L=60*R/x`; `P=L` if `L<=60`, else `P=min(100,60+ln(R/x))`.
- Reference acquisition: we use the completely multiplicative function with
  `f(p)=1` for primes `p=1 mod 3`, `f(p)=-1` for primes `p=2 mod 3`, and
  `f(3)=-1`.  For `n=10^6` its maximum absolute prefix sum is 7 (verified by
  direct computation), so `R=7` is stored.
- Edge cases: `n=10^6` is the only official case.  Values other than `+/-1`
  are invalid.

## 111 (distinct pairwise XOR set)

- Parsing: first integer `m`, then exactly `m` integers.  Elements must be
  distinct and in `1..n`; extra tokens rejected.
- Validity: `m >= floor(sqrt(n/2))`, and all `m*(m-1)/2` pairwise XORs must be
  distinct.  Pigeonhole bounds are used to reject impossible `m` before any
  quadratic work.  Duplicate XORs are detected with a byte array over the
  smallest power of two larger than `n` (at most `2^24` for `n<=10^7`).
- Score: reference `R=floor(sqrt(n/2))` (the statement guarantees this size is
  achievable).  `L=60*m/R`; `P=L` if `L<=60`, else
  `P=min(100,60+ln(m/R))`.
- Edge cases: if `R=0`, a nonempty valid set scores 100; this does not occur in
  the official tests.

## 183 (maximum independent set)

- Parsing: exactly `N` integers, each `0` or `1`; extra tokens rejected.
- Validity: for every input edge, at least one endpoint must be unselected.
  Multi-edges are harmless.
- Score: `K = number of selected vertices`; reference `R` read from the
  reference file.  If `K<=R`, `P=60*K/R`; otherwise
  `P=min(100,60+ln(K/R))`.
- Reference acquisition: a C++ heuristic (deterministic minimum-degree greedy,
  many randomized greedy orders, and degree-biased orders) produced a valid
  independent set for each test; the best observed size is stored.  These are
  lower bounds on the optimum, not proven optima.
- Edge cases: `K=0` is valid and scores 0.

## 205 (parenthesis transformation)

- Parsing: `Q`, then exactly `Q` pairs `(op,x)`.  `Q` must be `0..3n`; `op`
  must be `1..6`; operations 5 and 6 may be used at most twice each; extra
  tokens are rejected.
- Simulation: the current parenthesis string is kept in an implicit treap
  (sum and minimum-prefix data), so matching-parenthesis searches and the
  local rewrites are `O(log n)`.  Operations 1-4 are applied only when the
  exact structural pattern around the given leftmost `(` is present; their
  right-hand sides are implemented as reorderings of the matched character
  blocks, including empty `A/B/C`.  Operation 5 inserts `()` at position `x`;
  operation 6 removes a literal adjacent `()` starting at `x`.
- Validity: after all operations the string must equal `s2`.
- Score: `P=100` if `Q=0` and the final string equals `s2`.  Otherwise
  `Plow=60*max(0,(3n-Q)/(1.1n))`; `P=Plow` if `Plow<=60`, else
  `P=min(100,60+ln((1.9n)/Q))`.  No reference file is used.

## 207 (sorting against Jerry's swaps)

- Parsing: `R`, then exactly `R` index pairs, then the claimed integer `V`.
  `0<=R<=M`, indices in `[0,N-1]`; extra tokens rejected.
- Simulation: rounds are executed in order: Jerry's swap, then the submitted
  swap.  After `R` rounds the array must equal `0..N-1`; the checker also
  requires `claimed_V == R * sum |u_k-v_k|`.
- Score: `V=0` scores 100.  Otherwise `B,H` are read from the reference file:
  `Plow=60*max(0,(B-V)/(B-H))`; `P=Plow` if `Plow<=60`, else
  `P=min(100,60+ln(H/V))`.
- Reference acquisition: **limitation**.  We were not able to construct a
  reference sorted sequence for the very large official instances within the
  available effort.  The stored reference is therefore synthetic:
  `H=1` (a theoretical positive lower bound) and `B=10^18` (well above any
  possible `V`).  Consequently every valid output with `V>0` receives
  approximately 60 points, and `V=0` receives 100.  Parsing, simulation and
  validity checks are exact; only the reference scale is degenerate.
- Edge cases: `R=0` is valid only if the initial permutation is already sorted.

## 229 (LIS after ten range additions)

- Parsing: exactly 31 integers: the claimed length plus ten triples
  `(l,r,d)`.  More or fewer tokens are rejected.  `1<=l<=r<=n`,
  `|d|<=x`, and the claimed length must equal the computed LIS length.
- Computation: all ten range additions are accumulated in a difference array
  using 64-bit integers, then the strict LIS is computed in `O(n log n)`.
- Score: `a=0.6*n`, `Plow=100*len/n`; `P=Plow` if `Plow<=60`, else
  `P=min(100,60+ln(len/a))`.  No reference file is used.
- Edge cases: the claimed length is deliberately required to match the actual
  LIS of the post-operation array.

## 247 (pair transformation)

- Parsing: `Yes` or `No`, case-sensitive.  For `Yes`, an integer `M` then
  exactly `M` pairs with `1<=i<j<=N`; extra tokens rejected.  `M` is capped at
  `5,000,000` for resource safety.  A `No` answer must have no extra tokens.
- Validity: operations are simulated using old values simultaneously
  (`A_i,A_j <- A_j-1,A_i+1`).  The final array must equal `B`.
- Feasibility: `N=2` is special: reachable states are `A` itself and
  `(A_2-1,A_1+1)`.  For `N>=3` the condition is exactly `sum(A)=sum(B)`; this
  follows from the preserved sum and the fact that the six unit-transfer
  words on any three indices generate all sum-preserving integer vectors.
- Score: reference `m_std` read from the reference file.  If `m_std=0`, a valid
  zero-operation solution scores 100 and any positive `m` scores 0.  Otherwise
  `Plow=60*max(0,(2*m_std-m)/m_std)`; `P=Plow` if `Plow<=60`, else
  `P=min(100,60+ln(m_std/m))`.
- Reference acquisition: for feasible inputs we construct explicit operations
  offline.  A unit transfer between any two indices uses a third helper index
  and four operations (an identity found by exhaustive search over short words
  of the three allowed swaps).  The resulting `m_std` is the length of this
  valid sequence (at most four times the L1 difference).  For infeasible inputs
  `m_std` is stored as 1.
- Edge cases: correct `No` answers score 100; zero-operation instances use the
  `m_std=0` rule.  Intermediate values are allowed to leave `[1,100]`; only the
  final array is constrained.
