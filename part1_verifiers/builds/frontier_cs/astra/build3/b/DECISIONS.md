# Scoring checker decisions

All ten requested checkers are implemented in C++17. Each `checkers/<id>/`
directory is self-contained, with `check.cpp`, `common.h`, and, where needed,
`ref/<case>.ref`. Compile and invoke them as specified in the task. The last
stdout line is always `POINTS <x>`, in points from 0 to 100, with twelve digits
after the decimal point. Statements mentioning a ratio or `P/100` describe their
original reporting interface; this environment receives **P**, without dividing
by 100. The environment performs the arithmetic mean across input files.

## Missing comparison data and fidelity limitations

The supplied directory contains only statements, limits, and inputs. **None of
the comparison values or answer files mentioned by seven statements are
supplied.** Their original numerical scoring scales cannot be recovered from
these files. We freeze locally constructed replacements for problems **42, 48,
83, 111, 183, 207, and 247**. Their feasibility checks and stated formulas are
implemented, but their scores need not match an unavailable original judge.
The replacements are feasible comparison constructions, not claims of optimality.

Problem **42** has the most explicit missing dependency: the historical table
for `n <= 100` is absent. Its replacement is a documented local packing table;
it is **not** asserted to be the historical table. We retain the required
`s(n) = 2*s(ceil(n/4))` recursion, rather than substituting the integer-grid side
length for large cases. Problems **27, 205, and 229** need no reference files and
have no missing scoring constants.

`tools/generate_references.py [problems-directory]` rebuilds the references using
the two accompanying C++ constructors, without downloads or third-party
libraries. Complete witnesses are retained in `tests/witnesses/<id>/`; the
checker reads just the scalar reference data. The generated references do not
change in response to contestant outputs. Run the regression suite after
regenerating them to verify all witnesses against the checkers.

## Common parsing and resource decisions

- Parse ASCII whitespace-separated tokens. Line breaks are not significant,
  including where the statement asks for one value or triple per line. Require
  exactly the prescribed number of tokens and reject extra non-whitespace text.
- Integer syntax is an optional `+` or `-` followed by decimal digits. Leading
  zeros and negative zero are accepted. Fractions, exponents, overflow, and
  out-of-range integers are rejected. Counts are checked before allocations.
- Real syntax is C `strtod` syntax, including decimal/exponent and hexadecimal
  floating-point forms. Require complete token consumption and finite results.
  NaN and infinity are always invalid. Parsing is IEEE-754 double precision;
  representable underflow to zero follows `strtod` semantics.
- Output files must be regular files of at most **64 MiB**, and individual
  numeric/word tokens may have at most **256 bytes**. These bounds are generous
  for every supplied case, prevent oversized tokens or whitespace from consuming
  unbounded resources, and do reject excessively padded otherwise valid output.
  Named pipes and device files are rejected without blocking. The same file cap
  applies to trusted input/reference files; all supplied files fit easily.
- Index bounds, duplicates, feasibility, claimed totals, and final states are
  checked independently of the contestant. No optimality claim is trusted.
  Early rejection is allowed when the final score is already provably zero.
- Missing/malformed necessary references, missing output, and parsing/validation
  failures return zero. Valid zero-cost solutions and correct `No` answers may
  be scored without a reference where the statement explicitly permits this.
- The upper band is `min(100, 60 + ln(physical improvement factor))`, using the
  **natural logarithm with coefficient 1**. It is deliberately not rescaled to
  fill 60–100. Non-geometric scores use long-double arithmetic and explicit
  integer branch comparisons where appropriate.

## 27 — Rectangle-free grid

Validate bounds and distinct cells. On the smaller dimension, remember every
unordered pair of selected coordinates appearing in a column. A repeated pair
is exactly a forbidden rectangle. Accepted processing examines at most
`choose(min(n,m),2)` pairs, plus the selected points; invalid rectangles stop
immediately. This also handles one-row and one-column grids efficiently.

Compute `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` in long double.
For `K=0` return zero. Otherwise use `100*K/(1.5*U)` through 60 points and
`60+ln(K/(0.9*U))` above that, with the 100-point cap. No reference file or
geometric tolerance is used.

## 42 — Rotated unit squares

Require positive finite `L`, finite coordinates, and angles in `[0,180)` with
no angular tolerance. Decode doubles, then use long-double trigonometry and
geometry. A rotated square's horizontal and vertical half-extent is
`(|cos(a)|+|sin(a)|)/2`. Containment allows at most `1e-7` outward violation.
Compute `L-x` and `L-y` before subtracting the extent, so enormous finite
coordinates cannot hide a half-unit containment violation through rounding.

The phrase “minimum signed distance between their boundaries” is ambiguous for
intersecting polygons. We interpret its negative part as **minimum translational
penetration depth**, tested on the four unit separating axes of the two squares.
A pair is accepted when at least one axis has overlap at most `1e-7`; exact edge
and corner contact is accepted. A sweep ordered by x with an ordered y-set tests
only nearby centers. Previously accepted squares have bounded local density,
so even overlapping/adversarial arrangements cannot induce an all-pairs scan.
No hash-based spatial index or coordinate-to-integer conversion is used.

For square `n`, after geometry validation, award exactly 100 if
`L <= sqrt(n)+1e-12`, otherwise zero. This rule takes precedence over any
reference. For non-square `n`, read one positive comparison side `s` from the
reference file. Award `60*s/L` when `L>=s`; otherwise `min(100,60+ln(s/L))`.
The stated `L=0` full-score exception is infeasible for any positive number of
unit squares and does not bypass geometry.

The replacement base table is in `tests/witnesses/42/base_table.txt`, with
explicit packings in `tests/witnesses/42/base/<n>.out`. It searches a common
rotated square lattice at angles 0 through 45 degrees in 0.25-degree steps and
eight phases per lattice direction. For five squares it uses four unrotated
corner squares and a central 45-degree square, with side `2+sqrt(1/2)`.
The base entries needed by the supplied inputs are:

| n | local s(n) |
|---|---:|
| 5 | 2.7071067811865475 |
| 10 | 4 |
| 17 | 4.920869621119934 |
| 19 | 5 |
| 26, 28, 29 | 6 |
| 44 | 7 |
| 55 | 8 |
| 66, 67, 68, 74 | 9 |
| 85 | 9.899494936611667 |
| 89 | 10 |

Larger references follow the required recurrence, with witnesses made from four
translated copies of the child packing and excess squares discarded. Historical
table fidelity remains an acknowledged limitation.

## 48 — Sphere centers

Require exactly `n` finite triples. Apply the explicitly stated absolute
coordinate tolerance: each coordinate must lie in `[-1e-12,1+1e-12]`. This takes
precedence over later shorthand wording that says simply `[0,1]`. Coordinates
are not silently moved. A tolerated excursion outside the cube makes the
nonnegative inferred radius zero. Duplicate centers and face centers are
permitted, also with zero radius; there is no separately declared radius to
validate.

Compute pairwise squared distances and face distances in double precision,
with no extra radius tolerance. The supplied cases use the direct `O(n^2)`
algorithm (`n <= 4096`); a balanced kd-tree fallback is provided for larger
inputs. The radius is `max(0,min(face_distance,0.5*sqrt(min_pair_squared)))`.

Each reference has `B R`. Choose `B=1/(2*ceil(cuberoot(n)))`, the simple cubic
grid radius. Choose `R` as the actual double-precision geometric radius of the
best constructed simple cubic, face-centered cubic, or body-centered cubic
packing. Store full-precision centers and recompute their radius before freezing
`R`. A computed `R` may be infinitesimally below theoretical `B` through double
rounding; this correctly goes to the specified degenerate-reference branch.

If `R<=B+1e-15`, award 60 exactly when `rho+1e-18>=R`, otherwise zero. Else use
`60*max(0,(rho-B)/(R-B))` through 60, and `60+ln(rho/R)` above 60. A zero radius
is never a special full-score exception. Original `B,R` were unavailable.

## 83 — Completely multiplicative signs

Require exactly `n` values from `{-1,1}` and `f(1)=1`. A linear smallest-prime-
factor sieve verifies `f(i)=f(p)*f(i/p)` for every composite `i`, where `p` is
its smallest prime factor. This is sufficient for complete multiplicativity
on every product within the supplied prefix. Prime signs remain unrestricted.
Compute the maximum absolute prefix sum `M` exactly as an integer.

The reference is the measured maximum for the deterministic function
`f(3k)=-f(k)`, `f(3k+1)=1`, `f(3k+2)=-1`. This is a completely multiplicative
extension of the real nontrivial character modulo 3 with `f(3)=-1`.
Its supplied million-term witness has **R=7**. Read one positive integer `R`
and award `60*R/M` when `M>=R`, otherwise `60+ln(R/M)`. A valid function always
has `M>=1`; zero does not bypass validation. The original comparison function
was unavailable.

## 111 — Distinct pairwise XOR

Despite the statement's “any valid S” wording, the Scoring section explicitly
rewards size. Enforce both the minimum `floor(sqrt(n/2))` and pairwise XOR
uniqueness, then score the actual size. Validate distinct values in `[1,n]`.
If `b=bit_length(n)`, reject immediately when `choose(m,2)>2^b-1`; there are only
that many possible nonzero XOR values. A byte array of that size validates the
remaining pairs within the memory/time limits.

The reference is the size of a validated binary-field Sidon construction:
encode `(t,t^3)` over `GF(2^k)` in two k-bit blocks, XOR-translate the encoding
by 1, and retain values in `[1,n]`. Try degrees 1 through 12 with deterministically
found irreducible polynomials, take the largest candidate, and explicitly
validate all XORs and the minimum size. The actual set is retained as a witness.

Read one positive integer `R` and use `60*m/R` through 60 points, then
`60+ln(m/R)`. For `n=1` the minimum size is zero, so the empty set is valid but
scores zero. The original reference set was unavailable.

## 183 — Independent set

Read exactly `N` binary indicators. Count their ones and scan every input edge;
both endpoints selected is invalid. Parallel edges impose the same constraint
and do not affect the score. The empty set is feasible with zero points.

Generate the reference using 12 deterministic minimum-residual-degree greedy
runs with different tie orders, followed by up to three one-for-two exchanges
and greedy additions. Deduplicate edges for the reference constructor, validate
the winning independent set, and store its positive cardinality `R`. The checker
uses `60*K/R` for `K<=R`, otherwise `60+ln(K/R)`. No claim of maximum cardinality
is made; the original stored set was unavailable.

## 205 — Parenthesis transformation

Read `0<=Q<=3*n` and exactly Q operation/position pairs. Positions refer to the
**current** sequence. Insertion accepts any position from 0 through the current
length, including the end; deletion requires literal `()` at that position.
Insertion and deletion each have their own limit of two. Operations 1–4 must
match the stated pattern starting at the given opening parenthesis, with
balanced (possibly empty) A, B, and C. The arbitrary prefix/suffix need not be
balanced individually. The final entire sequence must equal the target.

An implicit treap stores characters, subtree sums, and minimum prefix sums.
Matching parentheses, insertion, deletion, and the equivalent character moves
take expected `O(log n)` each, including on deeply nested words. Treap priorities
are randomized per call; they affect performance only, never scoring. The
sequence can grow by only four characters. A separate direct string-pattern
oracle checks the rewrite semantics in the regression suite.

Only a valid zero-operation transformation earns 100. For positive Q use
`60*max(0,(3*n-Q)/(1.1*n))` when `10*Q>=19*n`, otherwise
`min(100,60+ln(1.9*n/Q))`. No reference file or tolerance is needed.

## 207 — Sorting against planned swaps

Read `0<=R_rounds<=M`, exactly that many pairs of indices, and one claimed
integer efficiency value. Apply Jerry's move first and the submitted move
second in every round. Dummy swaps are permitted, and there is no early stop
when sorting occurs. Require the final array to be the identity permutation.
Recompute the sum of distances and its product with rounds using signed 64-bit
integers, which safely cover the input bounds. Require the claimed value to
match exactly. Only a valid `V=0` solution earns 100 automatically.

Each reference contains `B H`. For any chosen round count, apply Jerry's entire
prefix to a copy, factor the resulting permutation into swaps of value labels,
and execute those swaps at their then-current positions during the real rounds.
Value-label permutations commute with Jerry's position permutations; the
constructor also independently simulates and checks its output.

`B` is the cost of this construction at all M rounds with ascending repair
order. Find the smallest feasible round count by binary search on the cycle
count condition. `H` is the best feasible cost from ascending, descending, and
two seeded shuffled repair orders at that count, plus ascending order at 32 and
2048 extra rounds, when permitted. The baseline is also a candidate for H, so
`B>=H`. Both baseline and target witnesses are retained. These are reproducible
heuristic answer values, not the missing original answer file or a proven
minimum.

For `B>H`, use `60*max(0,(B-V)/(B-H))` through 60, then `60+ln(H/V)` above it.
The statement leaves `B=H` undefined. Choose the reciprocal continuation:
for positive H, use `60*H/V` when `V>=H`, otherwise `60+ln(H/V)`. If `B=H=0`,
only a valid zero value earns points. None of the supplied references has
`B=H` or `H=0`.

## 229 — Ten range additions and LIS

Require one claimed LIS length and exactly ten nonempty intervals with integer
changes in `[-x,x]`. Zero changes and repeated intervals are allowed. Endpoints
are 1-based and inclusive. Apply additions using a difference array, with
64-bit temperatures so cumulative shifts may exceed the original temperature
range or become negative.

Recompute the **strictly** increasing LIS using lower-bound patience sorting in
`O(n log n)`. Require the claimed length to equal the recomputed length; it need
not be globally optimal over all possible choices of operations. Use
`100*len/n` when `5*len<=3*n`, otherwise `60+ln(len/(0.6*n))`. An empty LIS is
impossible for these nonempty inputs. No reference file is needed.

## 247 — Affine swap transformation

Accept exactly case-sensitive `Yes` or `No`. For `Yes`, require a nonnegative
operation count and ordered 1-based pairs `i<j`, and apply each assignment
simultaneously from the old two values. Intermediate values may be negative or
outside the printed input bounds. **Several supplied inputs themselves exceed
100 (up to 110)**; these are accepted instead of rejecting organizer data.

Reachability is decided exactly:

- For N=2, the only reachable arrays are A and its single transformed image,
  since that operation is an involution.
- For N>=3, equality of total sums is necessary and sufficient. For any
  `a<b<c`, the four operations `(a,b),(b,c),(a,b),(a,c)` add 1 at a and subtract
  1 at c, restoring b. Conjugating by other allowed transpositions yields unit
  transfers involving every coordinate. These transfers generate all integral
  vectors of sum zero. No intermediate-value bounds are imposed by the task.

A correct `No` receives 100; a false `No` receives zero. For reachable cases,
the reference constructor first greedily improves total absolute error with
single operations, then finishes with these exact unit transfers to/from an
anchor. Consecutive identical involutions are canceled. The complete sequence
is replayed by the checker, and its length is stored as `m_std`. Unreachable
cases store 0 and a `No` witness. These counts replace the unavailable original
standard solutions and are not guaranteed shortest.

For a valid `Yes`, `m=0` receives 100 only when A already equals B. If
`m_std=0`, positive m scores zero. Otherwise use
`60*max(0,(2*m_std-m)/m_std)` for `m>=m_std`, and `60+ln(m_std/m)` below it.
There is no invented operation-count limit. A declared count at least
`2*m_std`, or any positive count with `m_std=0`, returns zero immediately:
feasible and infeasible outputs both necessarily score zero in that situation.

## Validation and reproduction

Run `python3 tests/test_checkers.py [problems-directory]`. It compiles all ten
checkers using the requested compiler options, then runs each child with a
256 MiB address-space limit, 10-second CPU limit, and 20-second wall timeout.
`tests/results.json` records the completed checks and measured maximum wall
times. The suite includes:

- Every one of the 79 complete stored reference witnesses, including the five
  unreachable transformation instances, plus the sorting baseline witnesses.
- Empty and malformed outputs on all 106 supplied test inputs, feasible
  rectangle-free constructions, and ten-zero-operation LIS outputs.
- Positive examples for every checker; scoring transitions and zero-cost
  rules; extra/missing tokens; integer overflow; long tokens; nonfinite reals;
  out-of-range indices; duplicate/forbidden selections; and oversized files.
- Containment and overlap cases on both sides of the geometry tolerance,
  rotated contact, exact-square scoring, very large finite coordinates, and
  randomized comparison against an independent vertex-projection SAT oracle.
- Random bracket rewrite sequences checked against an independent string
  oracle, and 299,998 legal edits of a 200,000-character deeply nested word.

All checkers are delivered. The known imperfections are the missing original
reference scales listed above and the explicitly documented choices for
ambiguous geometry, parsing, and degenerate references.
