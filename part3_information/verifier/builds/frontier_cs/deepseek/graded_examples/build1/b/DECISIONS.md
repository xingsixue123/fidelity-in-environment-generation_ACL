# Checker decisions

All checkers are C++17 (`g++ -O2 -std=gnu++17`).  They obey the standard
invocation `<checker> <input> <output> <reference>` and print a final line
`POINTS <x>`.  Output parsing is whitespace based.  A checker rejects an
output (0 points) on malformed/non-numeric tokens, missing tokens, extra
non-whitespace tokens, out-of-range values, infeasible constructions, or
overflow of the parsed integers.  Numeric points are printed with 10 decimal
places.  The checkers never throw; all failure paths print `POINTS 0`.

## 111 -- Distinct Pairwise XOR Set

Validation: first token is `m`, then exactly `m` integers in `[1,n]`, all
distinct, with `m >= floor(sqrt(n/2))`.  Since `n <= 1e7`, a valid set has
fewer than about 6000 elements (there are at most `2^24` possible XORs), so
larger claims are rejected immediately and the pairwise check is `O(m^2)`.
Pairwise XORs are required to be all distinct.
Score: `X=m`; `R` is read from `ref/<case>.ref`.  For the given tests
`R = min(B, floor(n/B))` where `B` is the largest power of two with
`B^2 <= 2n`; this formula was identified from the graded examples and gives
the stored reference sizes (2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048,
2048, 2294).  Then use the statement's lower/upper formula with `a=R`.
The zero objective is not special-cased.

## 183 -- Maximum Independent Set

Validation: exactly `N` tokens, each 0 or 1; every edge has at most one
selected endpoint.  Duplicate edges are harmless.  `K` is the number of ones.
`ref/<case>.ref` stores the reference size `R`.  These were recovered from the
graded examples: `R = (4200,4200,4154,4154,3000,1830,1599,3475,3512,3512)`.
For case 1 the valid submitted set had `K=3938`, so `R` is 4200, not 3938.
Score uses `P_low = 60*K/R`, then the statement's `60+ln(K/R)` upper branch.

## 205 -- Sequence Transformation

The checker maintains the current parenthesis string in an implicit treap
(augmented with subtree size, balance sum, and minimum prefix balance), which
supports finding matching parentheses, character-at-position, and moving
whole balanced substrings in `O(log n)` per operation.  This avoids quadratic
string copies for `n=100000`.

The four structural operations were interpreted as tree/foresurgery moves on
the ordered forest of matched parentheses:

* Op 1: node `N` has first child `M`, and `M` has at least one child; move
  `M` immediately before `N`.
* Op 2: `N` has first two children `X,Y`; move `X` to be the first child of
  `Y`, then move `Y` immediately before `N`.
* Op 3: node `N` (following sibling `X`) has first child `Z`; move `X` to be
  the first child of `Z`, then move `Z` before `N`.
* Op 4: three consecutive siblings `X,Y,Z`; move `X` to be the first child
  of `Y`.

These are exactly the patterns in the statement with arbitrary valid
sequences `A,B,C,p,q`.  Positions are 0-indexed and, for ops 1-2, `x` is the
`(` of `N`; for ops 3-4 it is the `(` of the leftmost pattern tree (`X`).
Ops 5/6 insert/remove literal adjacent `()`; each may be used at most twice.
The total operation count must be at most `3n`.

After applying all operations the resulting string must equal `s2` exactly.
`Q=0` is worth 100.  Otherwise the statement's
`P_low = 60*max(0,(3n-Q)/(1.1n))` and the `60+ln(1.9n/Q)` upper branch are
used.  No reference file is needed.

## 207 -- Efficient Sorting

Validation simulates Jerry's first `R` swaps and the submitted swaps (0-indexed),
requires `0<=R<=M`, all indices in range, the final permutation exactly
`sorted`, and the printed `V` exactly equal to `R * sum |u-v|` (64-bit).
`V=0` gives 100.

The statement says the answer file stores `B` (baseline) and `H` (target), but
does not define them, and they are not present in the inputs.  We recovered a
pair consistent with the graded example: `B=3.28e15` and
`H=1152123625077281.2` (written in `ref/<case>.ref`).  These values reproduce
the owner's case-1 score 1.032592 exactly; the valid case-2/3 submissions have
larger `V`, hence 0.  This is the one checker whose hidden-test reference is
necessarily an inference rather than a derivation.  Scoring uses the
statement's `60*max(0,(B-V)/(B-H))` and `60+ln(H/V)` branches.

## 247 -- Transformation

Reachability:
* `N=2`: the only move is the involution `(x,y) -> (y-1,x+1)`, so `B` must be
  either `A` or `(A2-1,A1+1)` (0-indexed), in addition to equal sums.
* `N>=3`: reachable exactly when `sum(A)=sum(B)`.  Unit translations between
  any two indices can be built from four allowed moves using any third index
  as a helper, so all equal-sum vectors are reachable.

Output must be exactly `Yes`, `M`, and `M` pairs `i j` with `1<=i<j<=N`
(extra tokens are rejected).  Moves are applied simultaneously:
`new Ai = old Aj-1`, `new Aj = old Ai+1`.  A final array equal to `B` is
required.  `A==B` with `M=0` gives 100; `A==B` with any positive `M` gives 0
(per the zero-baseline rule).  A correct `No` gives 100.

Reference `m_std` is read from `ref/<case>.ref` when present.  The values for
cases 1-10 and 16-20 are the operation counts of the valid standard
sequences present in the graded `ex3` submission (it has a stray extra token
which makes the raw submission invalid, but its operation list reaches `B`
exactly): 649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, 147, 503,
18, 43, 2944.  Cases 11-15 are impossible, so their reference count is
irrelevant.  If no reference file is supplied, the checker falls back to a
constructive feasible length: for `N>=3`,
`m_std = 4 * sum_i max(0,B_i-A_i)` (one unit can be transferred between any
two chosen indices in four moves); for `N=2`, `m_std` is 0 if `A==B` and 1
otherwise.  The statement's lower/upper formulas are then applied.

## 27 -- Rectangle-Free Grid

Validation: `k`, then exactly `2k` integers; all points distinct and inside
`[1,n]x[1,m]`.  Rectangle-freeness is tested by transposing so the smaller
dimension is the row count (at most `sqrt(1e5)`), grouping columns by row, and
checking whether any two rows share at least two columns.  This is exact and
fast enough for `n*m<=1e5`.  `U` is computed exactly as in the statement with
`long double`, and the lower (`100*min(1,max(0,x/(1.5U)))`) and upper
(`60+ln(x/(0.9U))`) branches are applied.  `x=0` gives 0.

## 42 -- Square Packing

Geometry: each square is a unit square rotated by the given angle.  Containment
allows 1e-7 outward violation in any coordinate.  Pairwise separation uses SAT
over both squares' edge normals; a pair is accepted if on some axis the
projection overlap is at most 1e-7.  This matches the statement's
`minimum signed distance >= -1e-7` rule.  Angles must be finite and in
`[0,180)`; centers and `L` must be finite and `L>=0`.  Exactly `n` triples are
required.  A spatial hash with cell size `sqrt(2)+1e-6` restricts checks to
pairs whose bounding circles can intersect (center distance at most `sqrt(2)`).

Score: if `n` is a perfect square, use the exact-target rule (100 iff
`L<=sqrt(n)+1e-12`, else 0).  For non-square `n`, `s(n)` is read from
`ref/<case>.ref`.  The statement says `s(n)` is recorded for `n<=100` and
`s(n)=2*s(ceil(n/4))` for `n>100`; base values used by the official tests were
recovered from the graded examples:
`5:2.7072, 10:3+sqrt(2)/2, 17:4.6756, 19:4.885618083333333, 26:5.621317553782,
28:3+2*sqrt(2), 29:5.9344, 44:7, 55:7.987102239102571, 66:8.656852150633157,
67:8+sqrt(2)/2, 68:8.82287565, 74:9, 85:9.742644124729...., 89:9.9497475`.
The generated `s(n)` values reproduce the owner's example points to about
5e-7.

## 48 -- Sphere Packing

Validation: exactly `n` triples, all finite, coordinates in `[0,1]` (absolute
tolerance 1e-12).  `rho = min(0.5*min pairwise distance, min distance to a
face)` is computed in double precision.  The official `n` are at most 4096, so
the `O(n^2)` pair scan is used.

For every `n` the checker derives:
* `k = ceil(n^(1/3))`, `B = 1/(2k)` (the simple cubic baseline),
* `R = (1/(4*sqrt(2)*n))^(1/3)` (the Kepler-density comparison radius).
This reproduces every graded example point (e.g. `n=2`: `B=0.25`,
`R=0.4454493590`; `n=4096`: `B=0.03125`, `R=0.0350769390`).  The separate
`R<=B+1e-15` rule is implemented, as are the lower `60*(rho-B)/(R-B)` and
upper `60+ln(rho/R)` branches.

## 83 -- Completely Multiplicative Function

Input is the single case `n=1000000`.  Validation requires exactly `n`
integer tokens, each `+1` or `-1`, with `f(1)=1`.  Complete multiplicativity
is checked by a smallest-prime-factor sieve: for every `i>=2`,
`f(i)=f(spf(i))*f(i/spf(i))`.  This implies `f(xy)=f(x)f(y)` for all
`xy<=n` because the values are determined by prime exponents.

`M` is the maximum absolute prefix sum.  `ref/<case>.ref` contains `R=7`,
recovered from the graded example (`M=13`, owner point `60*7/13`).  The
lower/upper formulas are applied with `a=R`.

## Known risks / imperfect areas

* `207`: the actual baseline/target values `B,H` are not defined by the
  statement.  The chosen pair matches all provided graded examples exactly,
  but a hidden valid submission could receive a different score than the
  owner's checker for cases 2/3.
* `247`: the stored standard operation count `m_std` is not written in the
  statement, but the valid standard sequences in the graded `ex3` submission
  expose it for the feasible test cases; those counts are used in the ref
  files.  For any test without a ref file we fall back to a canonical
  constructive length.
* `111`, `183`, `42`, `48`, `83`: reference values were reconstructed from the
  statement plus the provided graded examples; they match all provided cases
  to numerical rounding but may not match an unobserved different reference
  file.
