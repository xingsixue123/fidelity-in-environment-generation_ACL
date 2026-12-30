# Checker decisions

All ten problems have C++17 checkers. Geometry, feasibility, operation limits,
and objective values are checked independently of contestant claims. The final
line is always `POINTS x` with twelve digits after the decimal point. Values are
in points, not the `[0,1]` ratio mentioned in some statements: the task's checker
interface takes precedence. Each file receives its own score; no checker
averages cases.

## Shared parsing and resource choices

- Whitespace separates tokens; line breaks are not enforced, including the
  one-value-per-line format in 183. Exactly the specified tokens are required;
  non-whitespace trailing content, missing values, and malformed tokens score 0.
- Integers use optional `+`/`-` followed by decimal digits. Integer overflow,
  decimal points in integers, and hexadecimal integer notation are rejected.
  Reals use the C `strtod` syntax, including exponent and hexadecimal floating
  notation. The entire token must parse, and NaN/infinity/overflow to infinity
  are rejected. Underflow follows double rounding. Negative zero is zero.
- Numeric tokens are limited to 256 bytes. Files are limited to 128 MiB and must
  be regular files. These defensive limits are far above ordinary valid output
  sizes for the supplied tests; unusually padded numeric tokens or excessive
  trailing whitespace can therefore be rejected. Reading is buffered and
  bounded, not an unbounded allocation of contestant output. Embedded NULs are
  not ignored. Bracket input strings have a separate 200,000-character bound.
- A bad file, exception, malformed output, infeasible construction, or unusable
  required reference yields 0 without a nonzero process exit. All counts and
  indices are checked before indexing or allocating contestant-sized structures.
- The natural logarithm has coefficient **one**, exactly as specified. Matching
  a positive physical reference earns 60; a small improvement earns only a small
  increment above 60. Scoring generally uses long double, with double geometry
  where expressly required by problem 48. Scores are capped at 100.
- The official inputs are read-only. No checker invokes a solver, uses the
  network, or depends on the original absolute input/source paths.

## Reference policy and known limitations

The input directory contains only statements, limits, and `.in` files. It has
none of the recorded comparison tables or answer files named in the statements.
The task explicitly permits preparing references, so the delivered `.ref` files
freeze measured objectives of validated constructions. They are not asserted
to be optimal. All seven reference-dependent problems have a reference for every
supplied test: **79 reference files** in total.

**Historical calibration cannot be recovered exactly for 42, 48, or 207.** Their
missing small-square table, sphere baseline/comparison radii, and sorting
baseline/target values are reconstructed as detailed below. In particular,
problem 42's small-instance table is a documented substitute, not a claim to
have recovered the unnamed original records. These are the known imperfections
relative to an unavailable historical judge. The feasibility checks and stated
score curves are implemented; no problem is a placeholder.

`testing/reference_manifest.json` records the frozen values and provenance.
`testing/prepare_references.py` explains how each was obtained and replays the
witnesses. The supplied solver files are examples, not a source of validity
exceptions: several produced invalid answers on the actual tests.

## 27 — Rectangle-free grid

Coordinates are 1-based and distinct. A repeated pair of selected columns in two
rows is exactly the forbidden rectangle. The grid is transposed internally so
the stored column-pair table uses the smaller dimension, at most 316. Duplicate
coordinates are rejected separately. Each distinct column pair is processed at
most once before acceptance or rejection, avoiding a large quadratic scan on
adversarial dense output.

`U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` is computed in long double. The
lower continuation and physical reference `0.9*U` are used literally. `k=0`
is feasible and scores 0. No reference file is needed.

## 42 — Rotated unit squares

`L` must be finite and positive; centers and angles must be finite; angles must
satisfy `0 <= a < 180` without angle wrapping. The half-width of a rotated square
in both container directions is `(|cos(a)|+|sin(a)|)/2`. Containment allows at
most `1e-7` outward violation. Coordinate differences are formed before adding
half-widths to avoid losing the entire unit-square width at huge coordinates.

The ambiguous signed boundary-distance wording is implemented as the usual
separating-axis penetration test: on the two local axes of each square, compute
the overlap of projected supporting intervals. A pair is accepted when at least
one axis has penetration at most `1e-7`. Thus edge/corner contacts are accepted.
Input is parsed as double; trigonometry and geometric intermediate calculations
use long double to reduce numerical cancellation. No extra relative tolerance
is introduced.

A sweep by center x, with an ordered active set by center y, tests only pairs
whose coordinate differences are at most 2. This safely contains every possible
overlap. A valid unit-square packing has bounded local density; an invalid dense
cluster is rejected as soon as an overlapping pair is found.

For square `n`, geometry must first pass, then the separate exact-target rule
is `100` iff `L <= sqrt(n)+1e-12`, otherwise `0`. The geometric tolerance does
not enlarge that scoring threshold.

For nonsquare `n`, reference format is `n s(n)`. The missing base table was
reconstructed by running the supplied packing solver on every needed base
`n<=100` and validating the output. For `n=5` it was improved by an explicit
packing of four axis-aligned corner squares and a central 45-degree square,
with side `2+sqrt(1/2)`. The frozen base table is:

| Base n | Recorded side |
| --- | --- |
| 5 | 2.7071067811865475 |
| 10 | 4 |
| 17 | 5 |
| 19 | 5 |
| 26 | 6 |
| 28 | 6 |
| 29 | 6 |
| 44 | 7 |
| 55 | 8 |
| 66 | 9 |
| 67 | 9 |
| 68 | 9 |
| 74 | 9 |
| 85 | 10 |
| 89 | 10 |

For every larger nonsquare case, repeatedly apply
`s(n)=2*s(ceil(n/4))` until reaching this table. The top-level comparison is
**not** replaced by `ceil(sqrt(n))`. The manifest is authoritative for the exact
stored floating values. References are comparison constructions, not optimality
claims.

## 48 — Spheres in the unit cube

Exactly `n` coordinate triples are required. The official `2<=n<=4096` range is
supported. Nonfinite coordinates are invalid. The explicit absolute coordinate
tolerance takes precedence over the later shorthand range statement:
`-1e-12 <= coordinate <= 1+1e-12` is accepted.

All pair squared distances and face distances are computed in IEEE double, in
`O(n^2)`. No tolerance is applied to the inferred radius. Duplicate centers and
face centers are permitted and give radius zero. A tolerated coordinate just
outside the cube gives a nonpositive face distance, treated as radius zero; it
cannot earn positive points. Coordinates are not moved inward to improve their
radius.

Reference format is `n B R`. With the original values absent, the cubic-grid
baseline is `B=1/(2*ceil(cuberoot(n)))`, using an integer cube-root ceiling. `R`
is the measured radius of the supplied solver's validated arrangement, serialized
with 17 significant digits. It can be microscopically below analytic `B` due to
rounding; it is deliberately not rounded up. The exact stated branch
`R<=B+1e-15` uses `rho+1e-18>=R` for its 60-or-0 result. The ordinary branch uses
the specified linear continuation and `ln(rho/R)` upper band.

## 83 — Completely multiplicative function

Exactly `n` integers, each `-1` or `1`, are required, and `f(1)=1`. A smallest
prime factor sieve checks `f(i)=f(p)*f(i/p)` for each composite `i`; by induction
this is sufficient for complete multiplicativity on the entire domain. Every
absolute prefix sum is recomputed. A valid objective cannot be zero.

Reference format is `n R`. The supplied solver's valid million-element function
was generated once and checked; its frozen maximum absolute prefix sum is
`R=50`. Runtime scoring uses only that stored number. Regenerating the randomized
solver may produce a different value; it does not change the delivered grading
configuration.

## 111 — Distinct pairwise XOR set

The explicit size requirement `m>=floor(sqrt(n/2))` is enforced. The contradictory
“any valid set”/“longest length” prose is resolved by the Scoring section: size
is the objective, and matching the reference gives 60 rather than binary full
credit. The sample's `n=49, m=4` meets the minimum because
`floor(sqrt(49/2))=4`; its six pairwise XORs are distinct.

Values must be distinct and in `[1,n]`. Every unordered pair's XOR is checked
using a byte table. Before allocating or enumerating pairs, reject a count for
which `m*(m-1)/2` exceeds the number of possible nonzero XORs. At the maximum
input this bounds enumeration by about 16.8 million pairs and storage by 16 MiB.
For `n=1`, the minimum is zero; an empty set scores 0.

Reference format is `n R`. The supplied solution generated only 2,047 values on
case 2, below the required 2,048, so it was not used for calibration. The included
independent generator uses `(x,x^3)` over `GF(2^d)`, translated by XOR 1 to exclude
zero, and selects a range of x whose encoded values fit the input. Every resulting
set is validated, including all pairwise XORs. Frozen sizes by case are
`2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.

## 183 — Maximum independent set

Exactly `N` binary selection tokens are required. Every input edge is checked
against the selected vertices; repeated edges simply repeat the same constraint.
An empty independent set is valid and scores 0. The cardinality is recomputed.

Reference format is `N R`, with `R>0`. Each reference is the size of a validated
independent set generated by the supplied solver. Time-dependent search results
are frozen in the delivered files. No maximum-independent-set claim is made.

## 205 — Parenthesis sequence transformation

Operations use the current sequence's 0-based positions. For operations 1–4,
the complete literal source pattern must exist with balanced, possibly empty
`A`, `B`, and `C`. Matching parentheses determine the decomposition; arbitrary
prefix and suffix context may surround it. The replacement is exactly the
stated right-hand side. Empty `A/B/C` and operations inside nested context are
supported.

Insertion is before position `x`, allowing `0<=x<=current_length`, including
append. Removal requires the literal substring `()` at `x`. Insertions and
removals each have their own maximum count of two. `0<=Q<=3n` is enforced, and
the entire final sequence must equal `s2`; no objective is awarded for an
unfinished transformation.

The simulator uses an implicit splay tree with subtree balance sums and minimum
prefix sums. Matching-bracket searches and character moves take amortized
`O(log n)`, for total `O((n+Q) log n)` time and `O(n)` storage. Traversal of trees
whose shape depends on output is iterative, avoiding adversarial stack overflow.
All six operations preserve balancedness after their local preconditions pass.

`Q=0` earns 100 only when `s1=s2`. Positive Q uses the stated `1.9*n` reference
and `1.1*n` linear denominator. No reference file is needed. The supplied source
directory has no solver for this problem; synthetic rewrites, independent
string simulation, and a 299,992-operation stress construction were used.

## 207 — Sorting with Jerry's swaps

Jerry's swap precedes the contestant swap in every round. Exactly `R` contestant
swaps are read, `0<=R<=M`, and dummy swaps are permitted. All indices are 0-based.
The complete final permutation must be sorted. The reported integer `V` must
equal the recomputed `R*sum(abs(u-v))`; 64-bit integers are sufficient for the
specified bounds. Even `V=0` requires a valid completed sorting sequence.

Reference format is `N M B H`. `H` is the objective of the supplied solver's
validated output, or the independent baseline if it is better. `B` is measured
from a separate valid construction: use all M rounds, track the target permutation
under Jerry's remaining swaps, and correct its first mismatching position each
round. Both constructions were replayed, including separate validation of the
baseline even though the ordinary formula gives it 0 points.

The missing answer-file calibration is therefore reconstructed from feasible
constructions. All official references have `B>H>0`. For the unspecified
degenerate case `B=H>0`, equal V earns 60, a better positive V uses
`60+ln(H/V)`, and a worse V earns 0. For `B=H=0`, only a valid zero-cost output
earns 100. A reference with `H>B` is rejected. For `H=0<B`, positive V uses
the ordinary lower band and valid zero V still earns 100.

## 229 — LIS after ten additions

Exactly ten range additions are required, including any zero changes used for
padding. Intervals are nonempty and 1-based, with `-x<=d<=x`. Temperatures after
all operations use signed 64-bit arithmetic; they need not remain within the
input temperature bounds. A difference array applies the changes, and an
`O(n log n)` lower-bound LIS computation enforces strictly increasing values.

The first output integer must equal the actual resulting LIS length. It is not
trusted as the objective, nor is an unsupported claim of global optimality
required. The scoring objective is the recomputed length, with physical
reference `0.6*n`. No reference file is needed. The supplied solver overclaimed
the resulting LIS on cases 1, 6, and 7 in the recorded run; those outputs properly
score 0. Independently measured no-op baselines were accepted on every file.

## 247 — Sequence transformation

`Yes` and `No` are case-sensitive. For `Yes`, the count and exactly that many
pairs are required; `1<=i<j<=N`. Both replacement values use the pre-operation
array values. Intermediate values may be zero, negative, or above 100; no bound
on them is stated. They are represented by checked signed 64-bit arithmetic.

The **actual supplied inputs contain values up to 110**, contradicting the
stated input bound of 100. The checker accepts signed 32-bit input values and
uses those supplied arrays as authoritative. Contestants are not penalized for
this test-generation discrepancy.

`No` is validated independently, not trusted from a reference:

- For `N=2`, the only reachable arrays are A itself and the result of the one
  available operation, which is an involution.
- For `N>=3`, equality of total sums is necessary and sufficient. For ordered
  indices `a<b<c`, operations `(a,b),(b,c),(a,b),(a,c)` add one to `A[a]`, subtract
  one from `A[c]`, and restore the helper. The reverse word transfers one back.
  Conjugating with a swap transfers between the other two positions. Repeating
  these transfers realizes every integer array with the same sum.

A correct `No` receives 100. A `Yes` sequence must finish exactly at B. A valid
zero-operation sequence receives 100. Reference format is `N possible m_std`;
the possible flag is informational for `No`, which is always decided from input.
Zero reference counts give 0 to positive-operation solutions, as specified.

Most supplied reference-solver attempts falsely returned `No` for equal-sum
instances. The independent generator first uses beneficial direct exchanges,
then uses the four-operation transfer above to fix each remaining coordinate.
Its complete sequences were replayed; their lengths define `m_std`.

There is no invented hard operation-count limit. For positive `m_std`, any
reported `m>=2*m_std` already has score 0 whether valid or invalid, so it returns
0 without scanning the rest of the operation sequence. All potentially
positive-scoring sequences are fully parsed and simulated.

## Verification

`testing/test_checkers.py` contains known-answer cases, malformed and oversized
files, randomized independent oracles for rectangle detection, square geometry,
sphere radii, multiplicativity, XOR collisions, sorting, bracket rewrites, and
LIS, plus constructive transformation tests. All four bracket patterns are
tested with every combination of five empty/nonempty A/B/C examples, inside
nested context. Every official file is exercised, and every prepared positive
reference is replayed. The recorded checker calls enforce the requested
10-second CPU / 20-second wall / 256-MiB memory limits. Exact counts, reference
scores, and measured stress timings are in `testing/test_results.json` and
`testing/reference_manifest.json`.
