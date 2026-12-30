# Checker decisions

All ten problems have standalone C++17 checkers in `checkers/<id>/check.cpp`.
Each directory contains its own `common.hpp`; compilation needs only the
include path specified in the task. References are ordinary text files at
`checkers/<id>/ref/<case>.ref`.

**Known limitations:** problems **207 and 247** use substitute numerical
references because the provided evidence does not determine the owner's
references. Their feasibility checks are complete, and they agree with all
provided grades, but scores on other feasible outputs can differ from the
owner's. The comparison constants for **42 and 48** are reconstructed from
rounded grades rather than supplied answer files; the reconstruction is
consistent with every available example. No checker identifies a contestant
output by filename, hash, or similarity to an example.

## Shared parsing and scoring policy

- Treat ASCII whitespace uniformly; do not enforce physical line breaks.
  Require exactly the specified tokens and reject trailing non-whitespace.
  This includes rejecting extra tokens following `No` in 247, as required by
  the owner's examples. A mathematically certain zero-score result may return
  zero without parsing the remaining tokens; this cannot change the award.
- Integers use optional `+`/`-` and decimal digits, with exact signed 64-bit
  overflow checks. Decimal points and exponent notation are not integers.
  Integer tokens may contain at most 64 digits, including leading zeroes.
- Reals use C `strtod`, including scientific and hexadecimal notation, and
  must be finite and occupy the entire token. Real tokens are limited to 256
  bytes. Underflow to finite zero is allowed and then checked geometrically.
- Reject output files larger than 128 MiB and stop any stream after 128 MiB.
  This deliberately rejects gratuitously huge whitespace or precision, while
  allowing far more space than normal outputs require. Input is streamed;
  oversized counts and tokens cannot cause unbounded allocation or scanning.
- Invalid, infeasible, truncated, unreadable, and malformed outputs receive
  `POINTS 0.000000000000`. Exceptions are caught. Scores use natural logarithms,
  the statement's coefficient **1**, and a final clamp to [0,100]. They are
  printed with 12 decimal places in points, not a fraction out of one.
- Contestant execution limits are enforced by the calling environment; a
  checker cannot infer a prior TLE from an output file. One owner example has
  no output because of TLE and is consequently excluded from output replay.
- Reference files are trusted organizer data. Missing required constants
  yield zero, rather than silently substituting a different baseline. The
  delivery includes every needed reference for all provided inputs.

## 27 — Rectangle-free points

Validate the count, coordinate bounds, and distinct cells. Orient the grid
with its smaller dimension as rows, and reject any row pair that occurs in
two columns. This is equivalent to a forbidden rectangle. At most
`min(n,m)^2` pair flags and `n*m` cell flags are allocated; invalid dense
outputs stop as soon as a repeated pair appears.

Compute `U=floor(min(n*sqrt(m)+m,m*sqrt(n)+n,n*m))` in double precision and
apply the stated continuation and logarithm. Zero points selected earns
zero. One-row and one-column instances are allowed. No reference file is
needed.

## 42 — Rotated unit squares

Require positive finite L, exactly n centers and angles, and `0 <= angle <
180`. Each square's axis-aligned extent is
`(|cos(angle)|+|sin(angle)|)/2`. Test all four container inequalities with
outward tolerance `1e-7`.

Interpret the otherwise ambiguous signed boundary-distance test as the
standard separating-axis penetration test: project onto both squares' unit
edge normals; separation or penetration of at most `1e-7` on any axis accepts
the pair. Touching is valid. A spatial map with width-two center buckets
finds all potentially overlapping pairs, including rotated squares; it
avoids quadratic work on the 100,000-square limit. Keys use finite doubles
instead of overflowing integer coordinate conversions.

For perfect-square n, award 100 exactly when the valid placement has
`L <= sqrt(n)+1e-12`; otherwise zero. Geometric tolerance does not enlarge
this separate scoring tolerance.

For other n, each reference file contains s(n). The following base table was
reconstructed from the owner scores. These simple decimal/radical values
reproduce **every** reported six-decimal grade, including cases sharing a
base under the recurrence. Since grades are rounded, they do not formally
identify the owner's unrounded constants uniquely.

| n | s(n) |
|---:|:---|
| 5 | 2.7072 |
| 10 | 3 + sqrt(1/2) |
| 17 | 4.6756 |
| 19 | 3 + 4*sqrt(2)/3 |
| 26 | 3.5 + 1.5*sqrt(2) |
| 28 | 3 + 2*sqrt(2) |
| 29 | 5.9344 |
| 44 | 7 |
| 55 | 7.9871 |
| 66 | 3 + 4*sqrt(2) |
| 67 | 8 + sqrt(1/2) |
| 68 | 7.5 + sqrt(7)/2 |
| 74 | 9 |
| 85 | 5.5 + 3*sqrt(2) |
| 89 | 5 + 3.5*sqrt(2) |

Use `s(n)=2*s(ceil(n/4))` repeatedly for n>100. In particular, do **not**
replace this comparison with the integer-grid side length. Only base entries
needed by the supplied tests are required. Apply `60*s/L` below 60 and
`60+ln(s/L)` above it.

## 48 — Spheres in a cube

Read exactly n finite triples. Use the explicit absolute coordinate
tolerance `1e-12` from the feasibility section, even though a later summary
says simply [0,1]. Do not clamp coordinates. An accepted coordinate slightly
outside the cube gives a nonpositive face bound and therefore zero on the
ordinary scoring branch.

Compute the minimum face clearance and half the minimum Euclidean center
distance in double precision. Coincident centers or face centers are valid
but ordinarily score zero. There is no additional radius tolerance. The
quadratic distance calculation is at most 8,386,560 pairs on the provided
tests (n<=4096). Exact zero-score early exits avoid needless distance work.

Each reference file contains `B R`, reconstructed as

```
B = 1/(2*ceil(cuberoot(n)))
R = cuberoot(sqrt(2)/(8*n))
```

The integer cube root is calculated using integer cubes. This single
comparison formula reproduces all nine positive examples and every zero
example; zero-only cases alone would not determine their comparison values.
R is a scoring comparison and need not be an attainable radius. Apply the
specified linear continuation and logarithmic upper band. Preserve both
absolute tolerances in the `R<=B+1e-15` special branch and its
`rho+1e-18>=R` comparison.

## 83 — Completely multiplicative function

Read exactly n values in {-1,+1}, require f(1)=1, and compute every prefix
sum. Sieve the smallest prime factor p of each i, and check
`f(i)=f(p)*f(i/p)`. These identities are necessary and sufficient for a
completely multiplicative extension. It is insufficient to check only
coprime factors or the prefix objective.

The reference contains **R=7**. The positive owner example has maximum
absolute prefix sum M=13 and score 32.307692, uniquely identifying the integer
R. Score by `60*R/M` or `60+ln(R/M)`. A valid function necessarily has M>=1;
there is no reachable zero-objective special case.

## 111 — Distinct pairwise XOR set

Enforce both distinct input values in [1,n] and the minimum cardinality
`floor(sqrt(n/2))`. The descriptive sentence saying maximization is unnecessary
does not override the explicit cardinality-based Scoring section.

Before allocating by m or enumerating pairs, apply the necessary pigeonhole
bound `m*(m-1)/2 <= 2^b-1`, where b is the bit length of n. Check every XOR
using a byte array of size `2^b` (at most 16 MiB). Duplicate values are
rejected separately. A valid empty set for n=1 still earns zero.

Each reference contains only R. In test order 1..10 the recovered sizes are
`2048,2048,2048,2048,2404,2048,2048,2048,2048,2294`. Inverting the positive
owner scores gives unique integers despite six-decimal rounding. No new
optimization baseline is substituted. Apply the stated cardinality score.

## 183 — Independent set

Read exactly N Boolean integers, count K, and scan every input edge to
reject selection of both endpoints. Parallel edges merely repeat the same
constraint. The empty independent set is valid and earns zero. Newline
placement is not significant.

Each reference contains R. In test order 1..10 the recovered cardinalities
are `4200,4200,4154,4154,3000,1830,1599,3475,3512,3512`. These integers are
uniquely recovered from the owner's positive examples. Award `60*K/R` for
K<=R and `60+ln(K/R)` otherwise.

## 205 — Parenthesis transformations

Replay the actual operations, using zero-based positions in the **current**
string. Pattern variables A, B, C are the complete balanced substrings
determined by matching parentheses. Operations 1..4 require the entire
stated pattern, including the third component in operation 4. A pattern may
start inside a larger enclosing pair; p and q need not independently be
balanced. Insertions may occur at any position from 0 through the current
length; deletion requires the two literal adjacent characters `()`.

Require Q<=3n and at most two insertions and two deletions independently.
Each operation preserves a valid bracket sequence. Finally compare every
character with s2. Q=0 earns 100 only if s1=s2. Merely declaring zero or
reaching a string of the right length is insufficient.

An implicit treap stores lengths, sums, and minimum prefix sums, supporting
matching and character moves in expected logarithmic time. Priorities use a
per-invocation randomized seed. Recursive depth is capped at 128 to guard
against stack exhaustion; this is a negligible-probability implementation
limit, not a new contestant restriction. Storage is bounded by 2n+4 nodes.
The four pattern rewrites are implemented as moves of opening brackets;
they are checked against an independent substring implementation in the
test suite. Apply the literal Q-based formula with a=1.9n. No reference file
is needed.

## 207 — Sorting with Jerry (reference approximation)

Require 0<=rounds<=M. For each round, apply Jerry's specified swap **before**
the contestant swap. Permit dummy swaps. Recompute the sum of distances and
V in signed 64-bit arithmetic, require the printed V to agree exactly, and
verify the final permutation is the identity. These arithmetic bounds fit
64 bits at the stated N and M. A feasible V=0 earns 100, including when
Jerry alone sorts the array.

Each reference contains `B H`. Only one supplied valid output has a positive
score: case 1, V=3243379531304430, P=1.032592. This gives one equation
`P=60*(B-V)/(B-H)` for two unknowns. The other positive-cost valid examples
score zero and only constrain B from above. The original pair of reference
values therefore cannot be recovered uniquely.

For a concrete substitute, `tools/sorting_reference.cpp` independently
constructs feasible solutions. It finds a feasible minimum round count by
cycle counting and binary search, sorts the permutation after Jerry's moves
by value transpositions, and schedules those value swaps at their current
positions during replay. Their actual V values are the substitute H:

| Case | H |
|---:|---:|
| 1 | 2223863164562235 |
| 2 | 2223376505749290 |
| 3 | 2237444530065118 |

Use one common B=3261232519588518.5 across the same-sized inputs, obtained
from `(60*V-P*H)/(60-P)` for case 1. This is a deliberate calibrated
approximation, **not a claim about the owner's hidden baseline**. It agrees
with all available grades and uses the stated scoring curve for arbitrary
other outputs, but those outputs may receive different points from the
owner's checker. The complete feasible reference solutions are retained in
`validation/reference_solutions/207/`.

If a future reference has B=H, define its continuous limiting behavior:
zero for V>H, 60 for V=H>0, and the logarithmic improvement for 0<V<H.
V=0 retains 100. Reject references with B<H or negative values. This
otherwise unspecified denominator edge case does not occur in the supplied
references.

## 247 — Array transformations (reference approximation)

Interpret updates simultaneously: save the old Ai before setting
`Ai=Aj-1, Aj=old_Ai+1`. Require 1<=i<j<=N and verify the complete final
array. Intermediate entries are unrestricted integers; the input range does
not impose an intermediate-value constraint. Some provided inputs also
exceed the stated input bound of 100, so that bound is not used to reject
them. Accept the case-sensitive verdicts `Yes` and `No` only.

Reachability is decided independently of the submitted verdict:

- For N=2, the only two reachable arrays are A and `(A2-1,A1+1)`, because
  the sole operation is an involution.
- For N>=3, equality of total sums is necessary and sufficient. Four
  allowed operations using a third index can transfer one unit from any
  chosen entry to any other while fixing all remaining entries. Repetition
  reaches every array with the same sum. The offline generator enumerates
  and verifies these four-operation identities.

A correct `No` receives 100. A wrong `No`, a wrong final array, or trailing
tokens receives zero. A valid zero-operation answer receives 100. For
positive m, apply the stated formula using m_std from the reference. With
m_std=0, positive m earns zero. Counts m>=2*m_std can return zero immediately:
even a feasible completion cannot earn positive points.

No provided feasible `Yes` output earns positive points: the examples contain
incorrect indices/final arrays or trailing tokens. Consequently **no
m_std can be inferred**. The reference files contain counts of independently
generated feasible solutions: repeatedly choose a swap reducing total
absolute error most, then use the four-operation unit transfers to finish.
The actual operation sequences are retained in
`validation/reference_solutions/247/`, and every sequence is replay-tested.
These supply honest feasible comparison counts, but are **not proven equal
to the owner's hidden counts**. Zero-operation and `No` scores are exact;
other feasible scores can differ.

## Reproduction and validation

From the delivery directory, with the supplied directories substituted for
SPEC and GRADED:

```
python3 tools/prepare_references.py SPEC GRADED
python3 tools/validate.py SPEC GRADED
```

The generator uses only local input files, owner grades, and local C++/Python
code. It writes a machine-readable derivation inventory to
`validation/reference_manifest.json`. It never modifies the supplied input
or graded-example directories.

The validator compiles every checker using C++17, enforces the 10-second CPU,
20-second wall, and 256-MiB address-space limits, and records:

- `validation/owner_results.json`: all **317 available owner outputs** agree
  after rounding to the owner's published six decimals.
- `validation/test_results.json`: **1,218 passing additional checks**, including
  constructed positive and zero-score
  outputs, malformed and oversized files, scoring boundaries, independent
  brute-force objectives, exhaustive small bracket operations, randomized
  valid operation sequences, polygon-clipping geometry comparisons, all
  constructed reference solutions, and maximum-size stress cases.
- `validation/summary.json`: counts and observed timings from the latest run.

The latest run's slowest individual checker call took about 0.12 seconds
wall time on this machine, with the stated resource limits applied.

The single missing owner output corresponds to a contestant TLE; there is no
file to check. Binaries under `validation/bin/` are build products and are
not needed for deployment; the delivered checkers compile from source.
