# Checker decisions

All ten problems have C++17 checkers at `checkers/<id>/check.cpp`. Each directory
also contains its own copy of `common.h`; it can be compiled independently with
the command in the task. Every checker exits normally and prints a final
`POINTS <number>` line, including on rejected output.

## Missing comparison data and completeness

The supplied directory contains only statements, limits, and input files. It
contains **none of the stored comparison/answer data** mentioned by problems
42, 48, 83, 111, 183, 207, and 247. This package supplies deterministic replacement
references for all 79 input files of those problems. Their construction is
described below. The reference generators also produce feasible witnesses,
which have been run through the checkers. Comparisons are fixed before grading;
they do not depend on contestant output.

**Calibration limitation:** scores for these seven problems cannot be promised
to match an unavailable original answer file. In particular, problem **42 is
imperfect with respect to its explicit requirement to use a recorded table for
n <= 100**: that table is absent and cannot be recovered uniquely. Its replacement
uses explicit packings, including rotated squares, and preserves the specified
recursive comparison rule for larger n. It does not substitute
`ceil(sqrt(n))` for the comparison of every test. No feasibility checker is left
as a stub. Problems 27, 205, and 229 need no external calibration and implement
their supplied scoring formulas directly.

## Common parsing and scoring policy

- Whitespace separates tokens; line boundaries are not enforced. This accepts
  equivalent layouts without changing the mathematical output. All required
  tokens must be present and trailing non-whitespace is rejected.
- Integer tokens are optional `+`/`-` followed by decimal digits. Overflow,
  fractional integers, malformed tokens, embedded NUL bytes, and out-of-range
  values are rejected. Counts are bounded before allocating memory or iterating.
- Real numbers are parsed with C `strtod`, including scientific and hexadecimal
  floating-point notation. NaNs and infinities are rejected, including finite
  spellings that overflow to infinity. Finite underflow to zero is allowed.
- Numeric/keyword tokens are limited to 128 bytes. Each file reader examines at
  most 64 MiB. Oversized tokens or files are rejected rather than consumed
  without limit. Problem 205's trusted input strings have their own `2*n` token
  bound. These practical parsing limits also apply to whitespace padding.
- Scores use the stated natural logarithm with coefficient **one**, not a
  percentage-scaled logarithm. Output is in **points from 0 to 100**, overriding
  the statements' references to reporting a ratio or two ratio channels. The
  last line has twelve digits after the decimal point. No rounding to integer
  points is applied; tiny positive scores may print as zero.
- Integer feasibility checks are exact. Scoring normally uses `long double`;
  sphere radii and the sphere score use `double` as explicitly requested.
  Geometry tolerances are discussed separately below. There is no extra
  tolerance at scoring breakpoints.
- A missing or malformed required reference gives zero, never an invented
  denominator. Reference-independent decisions, such as a correct `No` or a
  valid zero-operation completion, do not require a reference file.
- For problem 247, an operation count that can only earn zero is returned as
  zero immediately. This can skip validating the remainder of that output;
  it cannot give positive credit to an invalid output.

## 27 — Rectangle-free grid

The checker verifies bounds and distinct coordinates, then transposes the grid
if necessary so its smaller dimension is at most 316. For every column it records
the unordered row pairs. A repeated row pair is exactly a forbidden rectangle.
This avoids a quadratic comparison of all selected points and uses O(n*m) memory.

`U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` is computed using extended
precision. The lower award is `100*k/(1.5*U)` when at most 60; otherwise it is
`min(100, 60+ln(k/(0.9*U)))`. The lower expression's stated cap at 100 cannot
affect which branch is selected. Empty output sets are feasible and earn zero.
No reference file is needed. One-row and one-column grids are handled directly
by the same validation.

## 42 — Rotated unit squares

`L` must be positive and finite. Centers and angles are read as doubles and
geometry is evaluated in extended precision. Angles must satisfy `0 <= a < 180`
exactly; no angle tolerance or wraparound is applied.

Containment uses the exact axis-aligned half-width
`(|cos(a)|+|sin(a)|)/2`, permitting outward violation up to `1e-7`. Subtractions
are arranged so enormous finite coordinates cannot hide a unit square's
half-width through floating-point cancellation.

The statement's “minimum signed distance between their boundaries” does not
uniquely specify a penetration metric for intersecting polygons. This checker
uses the conventional separating-axis penetration test: on each of the four
unit edge-normal axes, compute center separation minus the sum of projected
half-widths. A pair is accepted if at least one signed gap is >= `-1e-7`.
Exact edge/corner contact is accepted. For disjoint squares, the sign suffices;
no positive-distance approximation changes feasibility.

Squares are swept in increasing x, with an ordered active set in y. Only pairs
whose center differences can be at most `sqrt(2)+epsilon` are tested. Since the
already-accepted prefix consists of disjoint unit squares up to epsilon, only a
bounded number can occupy any such neighborhood. Dense invalid submissions are
rejected promptly. Total work is O(n log n) and memory O(n).

For square n, the separate rule is implemented literally: valid geometry earns
100 only when `L <= sqrt(n)+1e-12`, otherwise zero. The looser geometry tolerance
does not replace the scoring tolerance.

For non-square n, a `.ref` contains one comparison side `s(n)`. In the absence of
the recorded table, base comparisons are the best of:

1. The integer grid construction.
2. A construction of `k*k+1` squares in side `k+1/sqrt(2)`, for `2 <= k <= 10`,
   discarding extra squares. Its base is four unrotated corner squares and one
   central square rotated 45 degrees. Extending by a unit top/right border adds
   `2*k+1` squares at each step.

For every larger n, **`s(n)=2*s(ceil(n/4))`** is applied repeatedly. Four copies
of the smaller packing provide a witness; excess squares are discarded.
Scoring is `60*s/L` for `L>=s`, and `min(100,60+ln(s/L))` otherwise. A zero-side
container cannot pass geometric validation for positive n.

## 48 — Congruent spheres

Exactly n triples are required. The supplied tests all have `n <= 4096`; the
checker explicitly supports this official range and uses the specified
all-pairs O(n²) method. The statement's hypothetical million-sphere extension
is not implemented.

The explicit absolute coordinate tolerance takes precedence over the later
informal statement requiring coordinates inside the cube: coordinates from
`-1e-12` to `1+1e-12` are accepted. Their coordinates are not moved. The minimum
face distance and pairwise squared distances are evaluated in IEEE double
precision. A tolerated outward excursion yields a zero usable radius. Duplicate
centers and centers on cube faces are allowed and also yield zero radius.

Each `.ref` holds `B R`. `B` is the radius actually obtained, in double
precision, from the regular cubic grid with `ceil(cuberoot(n))` centers per
axis, truncated to n centers. This avoids storing an idealized baseline a few
ulps above its own witness. `R` is the largest verified radius among that grid,
finite face-centered-cubic and body-centered-cubic lattice constructions, and
the opposite-corner diagonal construction for n=2. These are feasible
comparisons, not certified optimal packings. Both radii are stored with 17
significant digits and round-trip through double precision.

The checker applies `R<=B+1e-15` and `rho+1e-18>=R` exactly as specified. This
special branch awards only 60 or zero, even for an improvement. Otherwise the
lower award is `60*max(0,(rho-B)/(R-B))` and the upper award is
`min(100,60+ln(rho/R))`. No epsilon is added to ordinary distances or scores.

## 83 — Completely multiplicative signs

Exactly n integers from {-1,+1} are required, including `f(1)=1`. A
smallest-prime-factor sieve verifies `f(i)=f(spf(i))*f(i/spf(i))` for every i>1.
By induction on factorization, this is sufficient for complete
multiplicativity for every product within the output range. The maximum
absolute prefix sum M is recomputed; it is never trusted from output.

The replacement reference tests the two multiplicative functions determined by
`f(3)=+1` or `-1`, and by the nonzero residue of every other prime modulo 3.
Equivalently, strip powers of 3 and apply the real nontrivial character modulo
3, with the chosen sign for each stripped factor. The better function is
retained. Its verified maximum for the supplied million-element case is
**R=7**, stored as one integer in the `.ref`. The score is `60*R/M` for `M>=R`,
or `min(100,60+ln(R/M))` otherwise. A valid function cannot have M=0.

## 111 — Distinct pairwise XORs

The scoring section takes precedence over the description's conflicting claim
that maximization is unnecessary. A feasible set must still have at least
`floor(sqrt(n/2))` elements. Elements must be distinct and within [1,n]. Every
unordered pair XOR must be distinct. A pigeonhole bound on the number of
available nonzero XOR values rejects impossible counts before pair enumeration.
The XOR bitmap needs at most 16 MiB for the stated n bound.

References use the Sidon construction `(x, x^3)` over binary finite fields of
sizes 2^11 and 2^12. The two field coordinates are concatenated into an integer;
XOR translation by one avoids the zero element. Each construction is restricted
to [1,n], and the larger valid set is chosen. The generator explicitly verifies
every pair XOR and the minimum cardinality. Thus no unverified algebraic
assumption determines credit. The `.ref` stores the selected cardinality R.

The score is `60*m/R` through the reference and `min(100,60+ln(m/R))` above it.
For very small synthetic n where the minimum is zero, an empty set earns zero.

## 183 — Independent set

Exactly N binary integers are read. Every input edge is checked against the
selection, including repeated edges. The cardinality K is recomputed. Empty
independent sets are feasible and earn zero.

Each `.ref` stores the size R of a feasible independent set generated by
dynamic minimum-degree greedy selection. The best of 24 runs with fixed
pseudorandom tie-breaking seeds is retained. Duplicate edges are removed for
the generator's degree calculations, and its resulting set is checked against
all constraints. No optimality is claimed. The score is `60*K/R` through R and
`min(100,60+ln(K/R))` above it.

## 205 — Parenthesis transformations

The checker applies the **literal four patterns in the statement**, not an
abstract rotation that could permit other operations. A, B, and C are determined
by matching parentheses and may be empty. Indices refer to the current string
immediately before each operation. Insertions at the end are allowed; removals
must point to an actual adjacent `()` pair. The insertion and removal counters
are independent and each is capped at two. Q must be between 0 and 3n.

An implicit splay tree stores characters, subtree lengths, bracket sums, and
minimum prefix sums. Matching-parenthesis searches, moving openings, inserting,
and deleting take amortized O(log n). Traversals that can encounter an
adversarially deep tree are iterative; initial construction is balanced. The
final string must equal s2 exactly. This avoids O(n*Q) string copying and
unbounded recursive treap depth.

Only a successful zero-operation transformation earns 100. Otherwise the lower
award is `60*max(0,(3*n-Q)/(1.1*n))`, and when this exceeds 60 the award is
`min(100,60+ln(1.9*n/Q))`. A valid Q=3n transformation earns zero. No reference
is needed.

## 207 — Sorting against Jerry

Rounds are simulated in the required order: Jerry's planned swap first, then
the contestant's swap. Self-swaps are allowed. All R rounds are executed even
if an earlier prefix is sorted. The final array must be the identity
permutation. The printed V must **equal** the independently computed
`R*sum(abs(u-v))`; it is not ignored as a hint. Signed 64-bit integers safely
hold all costs at the stated limits. A valid V=0 earns 100.

Each `.ref` stores `B H`. The generator first applies a chosen prefix of Jerry's
swaps alone, sorts the resulting permutation using swaps of *values*, and
executes those value swaps at their current positions during the actual game.
Value swaps commute with Jerry's position swaps, so the final identity follows;
the complete schedule is also simulated to verify it.

The baseline B uses all M rounds and ascending-position cycle elimination.
The target H is the best verified cost among six fixed cycle-elimination orders
at each of four candidate round counts: the minimum feasible round count,
roughly 1% more, N, and roughly 10% more, clipped to M. The minimum feasible
round count is found by binary search using `N-number_of_cycles <= rounds`.
These are feasible heuristic costs, not a proof of global optimality.

The supplied references have B>H>0. The normal score is the stated
`60*max(0,(B-V)/(B-H))` below 60, then `min(100,60+ln(H/V))` for an improvement
over positive H. The unspecified B=H case is defined as 60 at V=H>0, zero for
V>H, and the logarithmic improvement for 0<V<H. If H=0<B, positive V uses the
ordinary lower expression. A validated zero cost always takes precedence.

## 229 — Ten range additions and LIS

Exactly ten nonempty intervals are required, including any chosen zero-change
operations. Indices are one-based and inclusive; each d must satisfy [-x,x].
The checker uses a difference array and signed 64-bit values, then computes the
**strict** LIS with `lower_bound`. The claimed first-line length must equal the
recomputed length. It need not be the globally optimal length; requiring that
would contradict the optimization scoring task.

The score is `100*len/n` through 60, and `min(100,60+ln(len/(0.6*n)))` above it.
No reference is needed. Equal temperatures cannot both extend a strict LIS;
temperatures after additions need not stay within their original input range.

## 247 — Affine swap transformations

Keywords are case-sensitive `Yes` and `No`. For `Yes`, operation indices must
satisfy `1 <= i < j <= N`, and each operation uses **both old values**
simultaneously. Intermediate values are unrestricted integers and may be
negative. The checker does not enforce the input statement's bound of 100 on
intermediate values or reject the supplied inputs containing initial values
above 100.

For N>=3, reachability is exactly equality of sums. Four legal operations on
any chosen triple can transfer one unit between two entries while restoring
the third. For example, on i<j<k, `(i,k),(j,k),(i,j),(j,k)` changes `(a,b,c)` to
`(a-1,b,c+1)`; analogous four-operation sequences give all six transfer
directions. This generates every integer difference vector of sum zero.
For N=2, the single available operation is an involution: only A itself and
`(A2-1,A1+1)` are reachable. A correct `No` earns 100; an incorrect `No` earns
zero, independently of the reference.

A feasible reference first greedily selects the single operation with greatest
strict decrease in total absolute error from B. Remaining discrepancies are
repaired by the four-operation unit transfers. The entire sequence is simulated
and its count is stored as `m_std`; impossible instances store -1. This is a
reproducible feasible reference, not a shortest-sequence certificate.

Successful m=0 earns 100. A positive m with `m_std=0` earns zero. Otherwise the
score is `60*max(0,(2*m_std-m)/m_std)` for m>=m_std, and
`min(100,60+ln(m_std/m))` for 0<m<m_std. Counts at least 2*m_std are returned as
zero without processing their operations. This also bounds work on arbitrary
huge counts without imposing a new positive-score operation cap.

## Reproduction and validation

The input directory remains read-only. To regenerate the references and their
witnesses from any equivalent input-directory path:

```sh
python3 tools/generate_references.py INPUT_DIRECTORY
mkdir -p validation/bin
g++ -O2 -std=gnu++17 tools/generate_graph_sort_refs.cpp -o validation/bin/generate_graph_sort_refs
validation/bin/generate_graph_sort_refs INPUT_DIRECTORY
python3 tools/test_checkers.py INPUT_DIRECTORY
```

The verification script compiles every checker with the requested C++17 options.
Every checker subprocess has a 10-second CPU limit, a 20-second wall timeout,
and a 256 MiB address-space limit. Tests cover all 106 supplied inputs, every
generated reference witness, feasible alternative outputs, wrong objectives,
truncated and extra tokens, nonfinite reals, integer overflow, NUL bytes, and
files exceeding the parser's 64 MiB limit. Hand-computed cases cover scoring
branches, exact-target and zero-cost cases, coordinate tolerances, and
construction-specific constraints.

Problem 205 additionally has exhaustive literal-string differential tests for
every position and operation 1–4 on every balanced string through five pairs,
random rewrite chains, nesting depth 100,000, and 299,998 valid operations at
random positions. The final measured results are in `validation/results.json`;
the test transcript is in `validation/test_run.log`. Reference witnesses are in
`validation/witnesses/` and can be regenerated by the two reference generators.
