# Checker decisions

All checkers are C++17 (`g++ -O2 -std=gnu++17`).  They read the three paths
`input`, `submission output`, `reference`.  The last stdout line is always
`POINTS <x>` with `x` clamped to `[0,100]`.  Every checker tokenises with
`operator>>`, so arbitrary whitespace/newlines are accepted; trailing
non-whitespace tokens are rejected.  Every invalid/malformed/infeasible output
prints `POINTS 0` and exits normally.  Doubles that are not finite are rejected.

## 111 - Distinct Pairwise XOR Set
- Parse exactly: `m`, then exactly `m` integers; no extra token.
- Feasibility: elements are distinct and in `[1,n]`; all pairwise XORs are
  distinct; `m >= floor(sqrt(n/2))` (integer arithmetic).  A pair-count bound
  against the next power of two above `n` rejects impossibly large `m` before
  doing the quadratic work; for `n<=10^7` this caps `m` at about 5792.
- Pairwise XORs are marked in a bitset of size `2^k` where `2^k>n`.
- `X=m`.  `R` is read from `ref/<case>.ref`.  The values were inferred from the
  graded reference submission and are:
  `1:2048, 2:2048, 3:2048, 4:2048, 5:2404, 6:2048, 7:2048, 8:2048, 9:2048, 10:2294`.
- Score: `60*X/R` if `<=60`, else `min(100,60+ln(X/R))`.

## 183 - Maximum Independent Set
- Parse exactly `N` binary values, one per vertex; extra tokens invalid.
- Feasibility: every input edge is checked; if both endpoints are selected the
  output is invalid.  Multi-edges are harmless.
- `K` = number of selected vertices.  `R` is read from `ref/<case>.ref`:
  `1:4200, 2:4200, 3:4154, 4:4154, 5:3000, 6:1830, 7:1599, 8:3475, 9:3512, 10:3512`.
- Score: `60*K/R` if `<=60`, else `min(100,60+ln(K/R))`; `K=0` gives 0.

## 205 - Sequence Transformation
- Parse exactly `Q`, then exactly `Q` pairs `(op,x)`; `0<=Q<=3n`, each op in
  `1..6`, op 5/6 used at most twice.  Extra tokens invalid.
- The string is represented as a forest of matched pairs (one implicit treap
  node per pair, children are another implicit treap), so all rewrites are
  `O(log n)` expected and no quadratic string walking is done.
- Rewrite interpretation (the natural tree version of the statement):
  - op1 at a group `G=((A)B C)`: replace `G` by `((A)B)` and `(C)`
    (requires the first child of `G` to be non-leaf).
  - op2 at `G=((A)(B)C)`: replace by `((A)B)(C)`.
  - op3 at `N1=(A)` followed by `G=((B)C)`: replace by `((A)B)(C)`.
  - op4 at `(A)(B)(C)`: replace by `((A)B)(C)`.
  - op5 inserts a leaf `()` at character position `x` (`0<=x<=len`).
  - op6 removes a leaf `()` starting at `x`; if the pair there is not empty the
    operation fails.
  `x` for ops 1-4 is the character position of the first explicitly grouped
  parenthesis (outer group for 1/2, first of the sibling groups for 3/4).
- After all operations the tree is serialised iteratively and compared to `s2`.
- `Q=0` is worth 100 only if the strings match.  Otherwise
  `Plow=60*max(0,(3n-Q)/(1.1n))`; if `Plow<=60` use it, else
  `min(100,60+ln(1.9n/Q))`.

## 207 - Efficient Sorting
- Parse exactly `R`, `R` index pairs, then one integer `V`; no extra token;
  `0<=R<=M`, all indices in `[0,N)`.
- Simulate every Jerry swap followed by the submitted swap.  The final array
  must be `0..N-1`, and the submitted `V` must equal `R*sum|u-v|` exactly.
- Reference file format: `B H` (two numbers).  The answer-file values were not
  available, so `B` was calibrated from the single positive graded case and
  `H` was chosen as `B/2` (a positive, plausible target).  This reproduces the
  graded points (`1.032592`, `0`, `0`), but on unseen submissions the upper
  branch depends on this assumption.
- `V=0` gives 100.  Otherwise `Plow=60*max(0,(B-V)/(B-H))`; if `<=60` use it,
  else `min(100,60+ln(H/V))`.

## 229 - LIS after ten range additions
- Parse a claimed length followed by exactly 10 triples `l r d`; no extra token.
  Validate `1<=l<=r<=n` and `-x<=d<=x`.
- Apply the additions with a difference array (64-bit), compute the actual
  strictly-increasing LIS with the usual `O(n log n)` algorithm, and use that
  actual length (the claimed first number is not trusted for scoring).
- `len/n <= 0.6`: `P=100*len/n`.  Otherwise `P=min(100,60+ln(len/(0.6n)))`.

## 247 - Array transformation
- Parse exactly `Yes`/`No`; for `Yes`, exactly `m` pairs with
  `1<=i<j<=N`, then no extra token.
- Feasibility: for `N>=3`, reachability is equivalent to equal sums (the
  allowed reflections generate translations by the root lattice).  For `N=2`
  the extra invariant is `(A1-A2+1)^2=(B1-B2+1)^2`.
- A correct `No` gets 100.  `No` on a feasible case gets 0.  A `Yes` output is
  simulated; it must end exactly at `B`.
- `m_std` is read from `ref/<case>.ref`.  For feasible cases the values are the
  operation counts of the valid reference sequences found in the graded
  `ex3` outputs (trailing extra token ignored for this purpose); infeasible
  cases use 0.  These sequences are known-valid but their minimality is not
  independently proved.
- If `m_std=0`, zero operations gives 100 and positive operations 0.  Else
  `Plow=60*max(0,(2*m_std-m)/m_std)`; if `<=60` use it, else
  `min(100,60+ln(m_std/m))`.

## 27 - Rectangle-free point set
- Parse exactly `k` and exactly `k` coordinate pairs; distinct, in range.
- Rectangle test: transpose if needed so the smaller grid dimension is the row
  count; each row is a bitset of columns.  The intersection of every row pair
  is checked with popcount; more than one common column means a rectangle.
  With `n*m<=100000` this is fast even for very thin grids.
- `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, `a=0.9U`.
  `L=100*min(1,max(0,k/(1.5U)))`; if `L<=60` use `L`, else
  `min(100,60+ln(k/a))`.

## 42 - Packing unit squares
- Parse `L` and exactly `n` triples `x y a`; finite, `0<=a<180`.
- Containment: all four rotated corners must be within `[0,L]^2` up to
  `1e-7` outward violation.
- Non-overlap: separating-axis test on the edge normals of both squares,
  accepting when the signed gap is at least `-1e-7`.  Candidate pairs are found
  with a spatial hash using 2.0-sized cells and the squares' bounding boxes;
  this handles `n` up to ~75k in the official tests.
- Square `n`: 100 iff `L<=sqrt(n)+1e-12` (after validity), else 0.
- Non-square `n`: `s(n)` is read from `ref/<case>.ref`.  The values were
  inferred from the graded baseline submission and are the recorded
  comparisons (in particular they are not replaced by `ceil(sqrt(n))`).
  Score: `60*s/L` if `<=60`, else `min(100,60+ln(s/L))`; `L=0` would be 100
  but cannot pass containment for `n>=1`.

## 48 - Sphere packing in a cube
- Parse exactly `n` triples; finite coordinates, each in `[0,1]` up to `1e-12`.
  Extra tokens invalid.
- `rho = min(face distance, half of every pairwise Euclidean distance)`.
- `B=1/(2*ceil(cuberoot(n)))` (naive cube-grid baseline) and
  `R=(1/(4*sqrt(2)*n))^(1/3)` (FCC-density comparison).  These reproduce every
  graded point exactly.  `R>B` for all allowed `n`.
- Score: `60*max(0,(rho-B)/(R-B))` if `<=60`, else
  `min(100,60+ln(rho/R))`; the `R<=B+1e-15` separate rule is implemented too.

## 83 - Completely multiplicative function
- Parse exactly `n` integers, each `+1` or `-1`; `f(1)` must be `+1`.
- Complete multiplicativity is checked with an SPF sieve:
  `f(i)=f(spf(i))*f(i/spf(i))` for every composite `i`; this certifies the
  prime-factorisation extension.
- `M=max|prefix sum|`.  `R` is read from `ref/1.ref` and is 7 (inferred from
  the graded submission whose `M=13` gave 32.307692).
- Score: `60*R/M` if `<=60`, else `min(100,60+ln(R/M))`.

## Known limitations
- 207: the official `B,H` answer-file numbers were not present in the inputs.
  Only one graded case has a non-zero score, so the `B,H` pair is
  under-determined.  The chosen pair reproduces all graded points; hidden
  submissions may score differently from the owner's checker.
- 247: `m_std` values come from the valid graded reference sequences; if those
  are not the owner's exact minimal values, scores for `Yes` outputs can differ.
- 42: the per-case `s(n)` values were recovered from the graded points; they
  are accurate to the printed six decimals, so tiny differences are possible
  for a different `L`.
