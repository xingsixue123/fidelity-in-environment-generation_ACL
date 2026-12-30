# Checker decisions

All ten problems have C++17 checkers. The supplied statements and the owner's
answers are the only sources used. No reference objective was replaced by a
heuristic estimate. All checkers are complete for the supplied test sets; the
deliberate parsing/resource restrictions below are the only additional output
limits. Inputs under `spec_b` were not modified.

## Common interface and parsing

- Compile each `checkers/<id>/check.cpp` with the requested C++17 flags and
  `-I checkers/<id>`. Each directory includes its own copy of `common.hpp` and
  is self-contained. The master copy is `checkers/common.hpp`.
- Invoke with input, output, and reference filenames. The sole output line is
  `POINTS <points>`, on the required **0–100 scale**, with **ten decimal places**.
  This preserves the precision of `points/100` with twelve decimal places in
  the owner's answer; the host's `POINTS` field is not changed to a 0–1 ratio.
  Scores use natural logarithms and are clamped to [0,100].
- Output is an ASCII whitespace-separated token stream. Space, tab, CR, LF,
  vertical tab, and form feed are accepted; line structure is never enforced.
  Every required token must be present. Any trailing non-whitespace is invalid.
- Integers use exactly `0` or `-?[1-9][0-9]*`, followed by problem-specific range
  checks. `+1`, `01`, `-0`, decimal points, and exponent notation are invalid
  integers. Conversion detects overflow before arithmetic.
- Reals use `[+-]?(digits(\.digits*)?|\.digits+)([eE][+-]?digits+)?`.
  Signed values and leading zeros are accepted. Hex floats, NaN, infinities,
  malformed exponents, and overflow to infinity are rejected. Conversion uses
  C `strtod` in the default C locale. Decimal underflow to finite zero is
  accepted, including signed zero, then geometric rules are applied.
- **Resource decision:** reject output files over **64 MiB** and tokens over
  **1,024 bytes**. These limits intentionally reject excessive whitespace or
  gratuitously long numeric representations even if otherwise valid. They
  comfortably accommodate ordinary full-size answers for all supplied tests.
  A buffered streaming reader bounds memory and scan time; counts are checked
  before allocations. The larger trusted bracket input strings have their own
  200,000-byte token limit. Missing/unreadable files and parsing errors return 0.
- Once zero is inevitable, a checker may return zero without consuming the
  remaining output. This does not accept malformed output for positive points;
  invalid and valid zero-point answers have the same required result.
- Reference files contain only public scalar objectives. No secrecy is needed
  or assumed, and contestants learning them does not bypass feasibility checks.
  As with the checker executable and test inputs, the harness must preserve
  reference-file integrity. References needed by a checker must be passed as
  its third argument; missing or malformed required references score zero.
- `validation/prepare.py` reproducibly installs the identical headers and
  generates the reference files. Numeric case stems (`1`, `2`, ..., `10`, ...)
  define test order, rather than lexicographic filename order.

## 27 — Rectangle-free grid

Coordinates and the declared count must be in range; repeated cells are invalid.
A repeated unordered pair of rows in two columns detects a forbidden rectangle.
The grid is transposed internally so the paired dimension is the smaller one.
This bounds memory by the input area and stops quickly on dense invalid output.

`U=floor(min(n*sqrt(m)+m,m*sqrt(n)+n,n*m))` is computed in extended precision.
The exact stated lower band and logarithmic improvement against `0.9*U` are
used. The empty set is valid and earns zero. No reference file is needed.

## 42 — Rotated unit squares

`L` must be positive and each angle must satisfy `0 <= angle < 180` with no
angle tolerance or normalization. All printed reals are parsed as doubles;
trigonometry, containment, and separating-axis calculations use extended
precision to reduce errors near the specified tolerance.

Containment tests the square's axis-aligned half-width
`(|cos(angle)|+|sin(angle)|)/2` on both coordinates. Each outward violation may
be at most `1e-7`. Pairwise separation uses the two unit edge normals from each
square: acceptance requires projection penetration at most `1e-7` on at least
one of those four axes, exactly as the owner specified. No additional geometric
tolerance is added. A sweep in x and ordered y window finds nearby pairs;
centers more than 2 apart on either coordinate cannot overlap. This avoids an
all-pairs calculation on the 75,592-square test, and rejects crowded invalid
arrangements promptly.

For square `n`, a geometrically valid answer earns 100 iff
`L <= sqrt(n)+1e-12`, otherwise zero. For non-square `n`, the reference files
contain the owner's recorded `s(n)`, with `s(n)=2*s(ceil(n/4))` repeatedly for
`n>100`. The original decimal constants are:

| m | s(m) | m | s(m) |
|---:|---:|---:|---:|
| 5 | 2.7072 | 10 | 3.7071067811865475 |
| 17 | 4.6756 | 19 | 4.885618083164127 |
| 26 | 5.621320343559643 | 28 | 5.82842712474619 |
| 29 | 5.9344 | 44 | 7 |
| 55 | 7.9871 | 66 | 8.65685424949238 |
| 67 | 8.707106781186548 | 68 | 8.822875655532295 |
| 74 | 9 | 85 | 9.742640687119286 |
| 89 | 9.949747468305834 | | |

Scores are `60*s/L` for `L>=s`, and `min(100,60+ln(s/L))` otherwise. The
formal zero-objective exception is unreachable for valid nonempty unit-square
packings. No unsupported reference value is invented for other non-square n.

## 48 — Spheres in a cube

Exactly n triples are read. Coordinate bounds have absolute tolerance `1e-12`;
coordinates within this tolerance are retained rather than clamped. The inferred
radius is the minimum face distance and half the closest pair distance,
calculated in IEEE double precision with no extra distance tolerance. A tiny
negative radius from an accepted coordinate just outside the cube is treated
as zero for scoring; both choices yield zero under the supplied references.
Coincident centers and centers on faces are valid zero-radius constructions.

Each reference file contains `B R`. The baseline uses an exact integer ceiling
cube root, `B=1/(2*k)`, rounded to twelve decimal places. The comparison is
`R=(4*sqrt(2)*n)^(-1/3)`, also rounded to twelve places. Generation uses
80-digit decimal arithmetic. In particular, perfect cubes do not use `R=B`.
The ordinary linear lower band and logarithmic upper band are implemented,
as is the statement's `R<=B+1e-15` special rule with its `1e-18` tolerance.

Pair distances are checked in O(n²). This checker intentionally supports the
official bound `n<=4096`, which covers every supplied input, rather than the
statement's hypothetical million-sphere extension.

## 83 — Completely multiplicative function

Require exactly n values in {-1,+1}, including `f(1)=+1`. A smallest-prime-factor
sieve verifies `f(i)=f(p)*f(i/p)` for every i; these identities are sufficient
for all complete-multiplicativity identities in the input range. The maximum
absolute prefix sum is computed with exact integers.

The reference is the owner's fixed `R=7`, embedded in the checker. No reference
file or alternative comparison function is used. Since `f(1)=1`, the objective
cannot be zero. Scores use `60*7/M` below the reference performance and
`60+ln(7/M)` above it, capped at 100.

## 111 — Distinct pairwise XORs

Any size `0<=m<=n` is allowed. In particular, the stated
`floor(sqrt(n/2))` size requirement is **not checked**, per the owner. Exactly m
distinct values in [1,n] are required. Every unordered pair XOR is inserted
into a bitset and repeats are rejected. A pigeonhole bound rejects impossible
declared sizes before reading or allocating large collections.

References in numeric test order are
`2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.
Scores are `60*m/R` through R, then `min(100,60+ln(m/R))`. The empty set earns
zero; valid small sets receive partial credit.

## 183 — Independent set

Read exactly N canonical integer flags in {0,1}. Reject any input edge with
both endpoints selected; repeated edges impose the same constraint. The empty
set is valid. Scores use actual selected cardinality with the stated linear
and logarithmic branches.

References in numeric test order are
`4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.
These are the owner's fixed stored objectives, not heuristic results.

## 205 — Bracket transformation

Require `0<=Q<=3*n` and exactly Q `(op,x)` pairs. Pattern matching follows the
four literal rewrite rules, with A, B, and C balanced (possibly empty). A
matching close is uniquely determined. Arbitrary surrounding p and q are
allowed. A pattern that crosses a closing parenthesis where another component
must start is invalid.

Positions refer to the current sequence and are zero-based. Insertion is
allowed at any position from 0 through the current length, including the end.
Deletion requires an actual adjacent `()` beginning at x. Operations 5 and 6
are counted separately and each may occur at most twice. After all operations,
the entire sequence must equal s2 exactly, including length.

An implicit randomized treap stores characters, subtree balances, and minimum
prefix balances. It finds matching parentheses and moves the required opening
characters in expected O(log n) time per operation. Fresh priorities prevent an
output from arranging nodes against a known fixed priority ordering. Nodes are
preallocated for at most four inserted characters.

Use the statement's lower band and reference `1.9*n`. Zero operations earn 100
only when the original sequence already equals the target. No reference file
is needed. The literal example and exhaustive small patterns are tested.

## 207 — Sorting with Jerry

Require `0<=R_rounds<=M`. Each round applies Jerry's swap first, then the printed
swap; indices are zero-based and self-swaps are legal. Exactly that many rounds
are simulated even if the array becomes sorted sooner. The final array must be
the identity permutation. The printed final V must exactly equal
`R_rounds*sum(abs(u-v))`; mismatches score zero. Signed 64-bit arithmetic covers
the maximum possible cost under the stated limits.

The owner's constants `B=3300000000000000` and `H=10000000000000` are embedded
for all three tests. Use the stated linear lower band, then
`min(100,60+ln(H/V))`. A valid V=0 earns 100, including a case Jerry sorts using
only contestant self-swaps. No reference file is needed.

## 229 — LIS after ten additions

Require the claim and exactly ten `(l,r,d)` operations. Intervals are nonempty,
one-based, inclusive, and each d lies in [-x,x]. Missing operations are invalid;
no-ops must be printed explicitly. Additions use a signed 64-bit difference
array. Intermediate and final temperatures may leave the input value range.

Compute the actual strictly increasing LIS using lower_bound, so equal values
cannot extend it. The printed claim must equal this length exactly; both
underclaims and overclaims are invalid. Score actual length with the specified
`100*len/n` lower band and `0.6*n` logarithmic reference. No reference file is
needed.

## 247 — Integer-sequence transformation

The initial token is case-insensitive `Yes` or `No`. A `No` must be the last
token. For `Yes`, require a nonnegative operation count and exactly that many
canonical pairs with `1<=i<j<=N`. Both assignments use the old values, and
the final array must exactly equal B. Intermediate values may be negative or
exceed 100; the statement imposes no intermediate bound. Several official
initial values already exceed 100, so those supplied values are retained.

Reachability is checked independently: for N=2, the only reachable arrays are
A and its single-operation image (the operation is an involution). For N>=3,
equal sums are necessary and sufficient when intermediate integers are
unrestricted. In transformed coordinates `A_i-i`, adjacent operations permute
coordinates; a distance-two operation plus such permutations transfers one
unit between coordinates. Thus any equal-sum integer vector is reachable.
This verifies all five supplied impossible cases, whose sums differ.

Stored reference counts in numeric order are
`649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982`, then five files marked
`-1` for impossible instances, then `147, 503, 18, 43, 2944`.
An impossible case accepts a correct `No` for 100 and gives `Yes` zero.

Use the stated lower band and logarithmic bonus against the supplied count.
A valid zero-operation transformation earns 100. If `m_std=0`, positive counts
earn zero. For positive references, any `m>=2*m_std` necessarily earns zero,
so the checker returns zero immediately rather than simulating an unbounded
number of zero-scoring operations. This preserves scores without inventing an
operation-count feasibility limit.

## Validation and reproduction

Run `python3 validation/run.py` to compile all ten checkers with the required
flags and execute the standard-library-only validation suite. An alternate
read-only input root can be supplied as `--input-dir PATH`.

The suite runs each checker subprocess with a 256 MiB address-space limit,
10-second CPU limit, and 20-second wall timeout. It includes:

- Checks on every supplied input: grid and sphere baselines, the million-value
  comparison function (independently confirming discrepancy 7), finite-field
  XOR constructions matching every stored size, greedy independent sets,
  actual sorting solutions for all three 200,000-element permutations, LIS
  no-ops, and all five impossible transformations.
- For 205, zero-operation controls using every official starting sequence,
  exhaustive small literal rewrites, random multi-operation comparisons with a
  separate string simulator, insertion/deletion checks, and a positive-scoring
  299,999-operation construction on 100,000 pairs. The official nonidentical
  targets are checked for rejection of zero operations; no full official
  bracket solver is supplied or needed by the checker.
- Positive, invalid, empty, boundary, logarithmic-band, and zero-objective
  examples; exhaustive rectangle subsets of a 3x3 grid; rotated-square checks
  against an independent vertex-projection implementation; exact V and LIS
  claim mismatches; integer overflow, malformed decimals, CRLF, extra tokens,
  embedded binary content, long tokens, and oversized-file rejection.

`validation/results.txt` records the completed run and timings. No checker
requires these validation scripts or constructed outputs at grading time.
