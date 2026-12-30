# Checker decisions

All checkers are C++17 programs named `check.cpp` in `checkers/<id>/`.  They read the
input file, the contestant output file and the optional reference file from
`argv[1..3]`, never write anything except the final `POINTS <number>` line, and
clamp every score to `[0,100]`.

General output parsing:
- Output is read as whitespace-separated tokens.  Trailing whitespace is ignored;
  any extra non-whitespace token is rejected unless the problem explicitly has a
  free-form suffix.
- The output file is read into memory with a cap (32–96 MB depending on the
  problem).  If the cap is exceeded the answer is rejected instead of risking a
  timeout or memory-limit failure.
- Integers must be complete base-10 tokens.  Doubles must be complete and finite
  (`strtod` with full-token consumption).  Empty, malformed, `nan`/`inf`, and
  truncated outputs score 0.

Reference values live in `checkers/<id>/ref/<case>.ref`.

## 27 — rectangle-free set
- Parses `k` and exactly `k` distinct pairs in range.
- Rectangle test: after optionally transposing so that the number of row groups
  is `min(n,m) <= 316`, sorts the columns of every row and checks every pair of
  rows for at least two common columns.  This is `O(min(n,m) * k)` worst case and
  is safe for `n*m <= 100000`.
- No reference file is used.  The score is the stated formula with
  `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, `a=0.9U`, computed in long
  double.  `k=0` scores 0.

## 42 — unit squares in a square
- Parses `L` and exactly `n` triples.  `L` must be finite, positive, and at most
  `1e12` (larger values are rejected as adversarial; they would score essentially
  zero anyway).
- Angles are accepted in `[-1e-9, 180+1e-9)` and then treated trigonometrically;
  this accepts a numerical 180 that is the same rotation as 0.
- Containment uses the stated `1e-7` absolute tolerance.
- Non-overlap uses the separating-axis test on the four edge normals with the
  stated signed-distance tolerance `1e-7`.  Pairs whose center distance exceeds
  `sqrt(2)+1e-9` are skipped (their circumscribed circles cannot overlap).
  Candidates are found with a spatial hash of cell size 1.5, so dense valid
  packings are checked in near-linear time.
- For square `n`, the exact rule `100 if L <= sqrt(n)+1e-12 else 0` is used.
- For non-square `n`, `s(n)` is read from the reference file.  I built a base
  table for `n=1..100` by running the provided reference solver for 42 (its
  achieved side length; most entries are `ceil(sqrt(n))`, with e.g. `s(5)` about
  `2.999502`), and for `n>100` used the statement's construction
  `s(n)=2*s(ceil(n/4))` recursively.  This is a genuine construction, is
  achievable, and is deliberately not replaced by `ceil(sqrt(n))`.

## 48 — spheres in a cube
- Parses exactly `n` finite triples.  Coordinates outside `[0,1]` by more than
  `1e-12` are rejected; coordinates within that tolerance are clamped to the
  cube.
- `rho` is computed exactly as defined: half the minimum pairwise center
  distance, and the minimum distance to any face.  No extra tolerance is applied
  to `rho`.
- The reference file stores `B R`.
  - `B` is the radius of the simple grid baseline used by the provided reference
    solver (`1/(2*max dimension)` over `m*k*l >= n`).
  - `R` is the geometric radius computed from the provided reference solver's
    output for that test.  For several tests (e.g. `n=24,171,729`) this is a few
    ulps below `B`; storing the computed `R` is important because the statement's
    `R <= B+1e-15` branch then compares `rho` against the actually achieved
    reference radius.
- The separate branch and the lower/upper branches are implemented exactly as
  written.

## 83 — completely multiplicative ±1 function
- Requires exactly `n` tokens, each `1` or `-1`.
- Requires `f(1)=1` and checks complete multiplicativity by
  `f(i)=f(spf(i))*f(i/spf(i))` for every `i=2..n`; this is equivalent to
  multiplicativity for all products up to `n`.
- `M` is the maximum absolute prefix sum.  `R=51` was obtained by computing the
  prefix maximum of the provided reference solver's output for the single test
  (`n=10^6`).
- Invalid functions score 0; valid functions use the stated `60*R/M` /
  `60+ln(R/M)` formula.

## 111 — distinct pairwise-XOR set
- Parses `m` and exactly `m` distinct values in `[1,n]`.
- The size threshold `floor(sqrt(n/2))` is **not** treated as a validity
  condition.  The statement's scoring has a lower band proportional to `X/R`, and
  the provided reference answer for one test (`n=8388608`) has size `2047` while
  `floor(sqrt(n/2))=2048`; enforcing the threshold would make the reference
  answer invalid.  Format, range and XOR-distinctness are the validity
  conditions.
- A pigeonhole bound (`m(m-1)/2 <= 2^bits-1`) is checked immediately after
  reading `m`, before reading the values, to reject absurd outputs without large
  allocations.
- XOR distinctness is checked with a bitset indexed by the XOR value.
- `R` is the size of the provided reference solver's output for each test.

## 183 — maximum independent set
- Parses exactly `n` tokens, each `0` or `1`.  Every input edge is checked for
  both endpoints selected.
- `K` is the number of selected vertices; `R` is the size of the provided
  reference solver's valid independent set for the test.
- Scores use `60*K/R` in the lower band and `60+ln(K/R)` in the upper band.

## 205 — parenthesis transformations
- Simulates the six operations on a balanced-parenthesis string using an
  implicit treap (order-statistic split/merge, subtree balance sums and prefix
  extremes).  Every operation is `O(log n)` after position lookup; `Q` up to
  `3n` is fast.
- Op 1–4 are matched exactly against the patterns in the statement, including
  the requirement in Op 1 that the inner group `((A)B)` has non-empty content.
  Semantics were cross-checked against a direct string-rewrite implementation on
  thousands of random small parentheses strings.
- Op 5/6 are limited to two uses each; Op 5 allows insertion at positions
  `0..len`; Op 6 requires an actual adjacent `()` at the given position.
- `Q` must be in `[0,3n]`, exactly `Q` operation lines must be present, and the
  final string must equal `s2`.
- No reference file is needed: the score uses the actual operation count `Q` and
  the statement's `a=1.9n`; `Q=0` gets 100.
- The provided reference set has no file for 205.  The checker was tested with
  the sample, with generated valid random sequences, and with a synthetic
  `n=100000, Q=300000` valid cycle (about 0.3 s).

## 207 — sorting game
- Parses `R`, exactly `R` swap pairs, and `V`.  Requires `0 <= R <= M` and
  `0 <= u,v < N`.
- Simulates Jerry's and the contestant's swaps in the stated order, requires the
  final array to be `0..N-1`, and recomputes
  `V = R * sum |u-v|`.  The printed `V` must equal the recomputed value.
- The reference file stores `B H`, where `H` is the value from the provided
  reference solver's output and `B=2H`.  No separate baseline file was supplied;
  `B=2H` gives a clean scale where matching the reference is 60, `V>2H` is 0, and
  `V<H` enters the upper logarithmic band.  `V=0` is awarded 100 as stated.
- Uses `__int128` for the efficiency value.

## 229 — LIS after ten range additions
- Parses a claimed length and exactly ten triples `l r d`.  Validates
  `1<=l<=r<=n` and `-x<=d<=x`.
- Applies the range additions with a difference array and computes the strictly
  increasing LIS with `lower_bound`.
- The score uses the **actual** LIS length after applying the operations.  The
  first integer of the output is parsed but not trusted: the provided reference
  solver's first line is inconsistent with its own operations on some tests, and
  the physical objective in the statement is the LIS after the ten operations.
- `x=0` forces all ten `d` values to be zero through the `-x<=d<=x` check.

## 247 — transformation with `(A_i,A_j) -> (A_j-1, A_i+1)`
- Reachability:
  - `N=1`: only `A=B`.
  - `N=2`: the operation is an involution, so only `B=A` or
    `B=(A_2-1, A_1+1)` is reachable.
  - `N>=3`: reachable iff `sum(A)=sum(B)`.  I verified with explicit affine-group
    words that the generated transformations include the zero-sum lattice
    translations (`(+1,-1,0)` etc.), so the group acts transitively on each
    equal-sum hyperplane.
- A correct `No` gets 100.  If the instance is reachable, `No` gets 0.
- For `Yes`, parses `M` and exactly `M` pairs, requires `1<=i<j<=N`, simulates
  the simultaneous update, and requires the final array to equal `B`.
- `M` is capped at 10,000,000 to bound adversarial outputs; larger outputs are
  rejected (they would score at most 0 under the formula anyway).
- `m_std` in the reference file:
  - 0 for the sum-mismatch (correct `No`) tests;
  - 13 for test 18, taken from the provided reference solver's valid `Yes`
    output;
  - for the other equal-sum tests, the number of operations produced by an
    offline translation-word constructor.  That constructor is valid but not
    claimed optimal; a contestant using fewer operations scores above 60.
- If `m_std=0`, a valid zero-operation answer gets 100 and a positive operation
  count gets 0, as stated.

## Known limitations / notes
- 42 and 48 reference values come from the provided heuristic reference
  solvers plus the baseline formulas.  They are valid, achievable reference
  constructions; they are not claimed to be globally optimal.
- 207 has no supplied baseline value, so `B=2H` is used as documented above.
- 229 deliberately ignores the claimed LIS length and scores the actual LIS.
