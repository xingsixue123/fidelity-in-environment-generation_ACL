# Checker decisions

All ten problems have complete C++17 checkers. No scoring rule is replaced by a
heuristic or an estimated reference. All input files were treated as read-only.
The delivered scope is the 106 supplied test inputs; in particular, problem 48
supports the stated official maximum of 4,096 centers.

## Shared protocol, parsing, and resource choices

- Each `checkers/<id>/check.cpp` compiles independently with the command in the
  task. Each directory contains its own copy of `common.hpp`; the master copy is
  `checkers/common.hpp`.
- Every answer is a whitespace-separated token stream. ASCII space, tab, LF,
  CR, vertical tab, and form feed are accepted, including CRLF and arbitrary line
  layouts. Other bytes, including NUL and Unicode whitespace, are not separators.
- Integer tokens have canonical decimal syntax: `0`, a positive digit followed
  by digits, or `-` followed by a nonzero digit and digits. `+1`, `01`, `-01`, and
  `-0` are rejected. Values must fit signed 64-bit integers and the particular
  field's bounds. Negative intermediate array values in problem 247 are allowed.
- Real tokens accept `[+-]?(digits(\.digits*)?|\.digits+)([eE][+-]?digits+)?`.
  Examples include `1`, `1.`, `.5`, `+00.5`, and `-0e2`. They are converted to
  IEEE-754 `double`. Hexadecimal floats, NaN, infinity, malformed exponents, and
  overflow to infinity are rejected. Decimal underflow to a finite zero or
  subnormal is accepted. No geometric epsilon is applied to angle bounds.
- Only whitespace may follow a complete answer. Missing records, extra records,
  and extra text receive zero. Problem 247 can stop early for operation counts
  whose score is necessarily zero; invalid output and valid zero-score output
  have the same observable result.
- **Resource decision:** at most 64 MiB of output and 4,096 bytes per real/token
  spelling are accepted. Integer spellings are limited to 20 bytes. These limits
  intentionally reject otherwise valid answers padded with excessive whitespace
  or extreme decimal precision. Output is read through a fixed-size buffer, not
  loaded into memory. Oversized declared counts are range-checked before
  allocation or bounded using necessary feasibility conditions. Exceptions,
  missing files, and malformed required references produce zero points.
- Scores use the statement's natural logarithm with coefficient **1**, not a
  rescaled logarithm. Scores are clamped to `[0,100]`. The owner's ratio format
  and the task's point-scale protocol are both emitted:

  ```text
  RATIO 0.600000000000
  POINTS 60.0000000000
  ```

  The last line is always `POINTS` in points, with ten decimal places, equivalent
  to twelve decimal places for the ratio. Scores are not rounded to integers.
  Geometry in problem 48 uses double arithmetic throughout; other score
  calculations use `long double` to avoid unnecessary loss of precision.
- Reference files contain only numeric grading constants, never secret witness
  solutions. Confidentiality is not assumed or needed. The environment must
  preserve checker/reference integrity, as it must preserve input integrity;
  making the values visible to contestants cannot create a false valid answer.
- Files named `1.in`, ..., `10.in`, etc. use **numeric case order**, not
  lexicographic order. `tests/prepare_references.py` reproduces every reference
  from the owner's answers using only the standard library and also refreshes
  the local header copies.

## 27 — Rectangle-free points

Require exactly `k` distinct, in-bounds cells, with `0 <= k <= n*m`. Empty sets
are valid and earn zero. Group cells by the longer grid dimension and remember
pairs of coordinates from the shorter dimension. A repeated pair is exactly a
forbidden rectangle. This also bounds work on dense invalid answers: rejection
occurs after at most one more pair than the number of possible distinct pairs.

Compute `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` with extended precision.
Use `L=100*min(1,k/(1.5*U))`; if `L<=60`, award `L`, otherwise
`min(100,60+ln(k/(0.9*U)))`. No reference file is needed. No artificial
full-score exception applies to an optimal or empty construction.

## 42 — Rotated unit squares

Require positive finite `L` and exactly `n` finite center/angle triples with
`0<=angle<180`. Read doubles, then use extended precision for trigonometry,
containment, and SAT calculations. Containment checks all four bounds of each
square's axis-aligned bounding box with outward tolerance `1e-7`. Subtracting a
center from `L`, rather than adding a small half-width to a huge center, avoids
losing the boundary test at very large coordinates.

For each candidate pair, project onto the two unit edge normals from each
square. Accept the pair if **at least one** axis has interval overlap at most
`1e-7`, as explicitly specified by the owner. Touching is accepted. This is not
a vertex-only test or a Euclidean distance between boundary points.

Two-unit spatial cells find all potentially overlapping pairs. An ordered map
avoids adversarial hash collisions; cell coordinates are floating-point keys so
that large finite coordinates do not overflow an integer conversion. At
magnitudes where neighboring cell keys round together, distinct representable
centers are already farther apart than a square's diameter. Bucket occupancy
stays bounded for accepted packings; collocated/overlapping squares fail early.

For square `n`, independently require feasibility, then award 100 exactly when
the parsed `L<=sqrt(n)+1e-12`, otherwise zero. None of the official inputs use
this branch, but it is tested. For other `n`, use the owner's recorded values:

| m | s(m) | m | s(m) | m | s(m) |
|---|---|---|---|---|---|
| 5 | 2.7072 | 10 | 3.7071067811865475 | 17 | 4.6756 |
| 19 | 4.885618083164127 | 26 | 5.621320343559643 | 28 | 5.82842712474619 |
| 29 | 5.9344 | 44 | 7 | 55 | 7.9871 |
| 66 | 8.65685424949238 | 67 | 8.707106781186548 | 68 | 8.822875655532295 |
| 74 | 9 | 85 | 9.742640687119286 | 89 | 9.949747468305834 |

Apply `s(n)=2*s(ceil(n/4))` repeatedly while `n>100`, using exact integer ceilings
and decimal scaling. The resulting `s(n)` is the single number in each `.ref`.
Award `60*s(n)/L` at or below 60; otherwise `min(100,60+ln(s(n)/L))`. A zero
container cannot contain a unit square, so it cannot trigger the zero-objective
exception. No comparison value is estimated from a grid construction.

## 48 — Sphere centers

Require exactly `n` triples, each coordinate within `[-1e-12,1+1e-12]`. There is
no printed radius. Compute the minimum face distance and all squared pairwise
distances in double precision; take half the square root of the least squared
distance and the minimum with the face distance. There is no distance epsilon.
Coincident centers and centers on faces have radius zero. A center tolerated
just outside the cube gives nonpositive radius and zero points; it is not moved
inward to improve the score.

Each reference stores `B R`. `B=1/(2*ceil(cuberoot(n)))` uses an exact integer
cube-root ceiling. `R=(4*sqrt(2)*n)^(-1/3)`. Both are computed offline with
70-digit decimal arithmetic and rounded to **12 decimal places**, as required.
In particular, the perfect-cube cases still have `R>B`.

Use `60*max(0,(rho-B)/(R-B))` until 60, then
`min(100,60+ln(rho/R))`. The specified `R<=B+1e-15` branch is implemented as
60 when `rho+1e-18>=R`, zero otherwise; it never occurs in the supplied refs.
The quadratic distance calculation is appropriate for all supplied tests.

## 83 — Completely multiplicative signs

Require exactly `n` integers in `{-1,+1}`, written in the permitted integer
syntax, so a positive sign is spelled `1`. Require `f(1)=1`. A smallest-prime-
factor sieve checks `f(i)=f(p)*f(i/p)` for every `i>=2`. These conditions are
equivalent to complete multiplicativity for all products within the domain.

Compute the maximum absolute prefix sum `M` exactly. The reference is exactly
`7`. Award `60*7/M` through 60, then `min(100,60+ln(7/M))`. Valid functions have
`M>=1`. The tests reconstruct the owner's prime-sign assignment, including
`f(3)=-1`, and independently verify that its maximum is 7.

## 111 — Distinct pairwise XORs

Require exactly `m` distinct integers in `[1,n]`. As explicitly clarified by
the owner, **do not enforce** `m>=floor(sqrt(n/2))`; even an empty set is valid.
Every unordered pair of distinct elements must have a distinct XOR. If `u` is
the smallest power of two strictly greater than `n`, reject immediately when
`m*(m-1)/2>u-1`, a necessary pigeonhole condition. Otherwise, a bitset of `u`
bits checks every pair exactly, using at most 2 MiB on the official inputs.

References in numeric test order are:
`2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.
Award `60*m/R` through 60, then `min(100,60+ln(m/R))`. Empty sets earn zero.
The references are the owner's stored sizes, not constructed substitutes.

## 183 — Independent sets

Read exactly `N` canonical integers in `{0,1}`. Check every input edge against
the chosen vertices; repeated edges impose the same condition and are harmless.
The all-zero selection is valid and earns zero.

References in numeric test order are:
`4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.
For selected cardinality `K`, award `60*K/R` through 60, then
`min(100,60+ln(K/R))`. No greedy result replaces any reference.

## 205 — Parenthesis transformations

Require `0<=Q<=3*n` and exactly `Q` operation/position pairs. Every position is
relative to the **current** string. Operations 1–4 must match the entire stated
pattern, with `A`, `B`, and `C` balanced, possibly empty, substrings. Matching
parentheses uniquely determine the decomposition. Arbitrary surrounding `p`
and `q` are preserved. Merely matching the initial few characters is insufficient;
the required following sibling or nested opening is checked as applicable.

Insertion accepts any gap from zero through the current length, inclusive.
Removal requires the literal adjacent substring `()`. Both special operations
are counted separately and allowed at most twice. Intermediate lengths may
differ from `2*n`, including becoming zero in a small instance. The final string
must equal the target exactly.

A randomized implicit treap stores characters, subtree lengths, balance sums,
and minimum prefix sums. Matching and character relocation take expected
logarithmic time; an operation never scans or copies a long substring.
Priorities use fresh runtime entropy to prevent a contestant from selecting a
pathological arrangement from a known priority sequence. Randomness affects
only tree shape, never validity or scores. Final equality is checked by actual
characters, not a probabilistic hash.

After validation, `Q=0` earns 100. Otherwise use
`60*max(0,(3*n-Q)/(1.1*n))` through 60, then
`min(100,60+ln(1.9*n/Q))`. No reference is needed.

## 207 — Sorting with Jerry

Require `0<=R_rounds<=M`, exactly that many in-bounds swap pairs, and a final
canonical nonnegative integer `V`. Execute Jerry's swap first and the contestant's
swap second in every round, even if the array becomes sorted early. Self-swaps
are allowed. Check every final entry against its sorted position.

Compute `V=R_rounds*sum(abs(u-v))` exactly in signed 64-bit arithmetic; the input
bounds put its maximum below `7.2e16`, safely below overflow. A printed mismatch
in **either direction** earns zero. With zero rounds, the initial array must
already be sorted and the claimed value must be zero.

Each reference is exactly `3300000000000000 10000000000000`, meaning `B H`.
A valid `V=0` earns 100. Otherwise use
`60*max(0,(B-V)/(B-H))` through 60, then `min(100,60+ln(H/V))`.

## 229 — Ten range additions and LIS

Require a claimed length in `[1,n]` and **exactly ten** triples satisfying
`1<=l<=r<=n` and `-x<=d<=x`. A zero increment is allowed, but the interval must
still be nonempty and in bounds. Missing operations are never supplied as no-ops.

Use a 64-bit difference array to apply all additions, then compute the strictly
increasing LIS with `lower_bound`. Repeated values do not extend the LIS.
The claim must equal the computed length exactly; neither overclaims nor
underclaims earn points. Award `100*len/n` through 60, then
`min(100,60+ln(len/(0.6*n)))`. Even `len=n` is governed by this logarithmic rule,
not an invented 100-point completion bonus. No reference is needed.

## 247 — Sequence operations

The first token is exactly `Yes` or `No`, case-insensitively. `No` requires EOF
after whitespace and earns 100 precisely on a stored impossible test. This
uses the owner's classification, not an unproved sum-only reachability rule.

For `Yes`, require a nonnegative operation count, exactly that many index pairs
with `1<=i<j<=N`, and final equality to `B`. Assign the two replacement values
simultaneously using the old entries. There is no positivity or `[1,100]`
restriction on intermediate states. A valid zero-operation answer earns 100.

Each reference contains `m_std`, with `-1` as the explicit impossible marker.
In numeric test order these are:
`649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982,
-1, -1, -1, -1, -1, 147, 503, 18, 43, 2944`.

For positive `m_std` and `m`, use
`60*max(0,(2*m_std-m)/m_std)` through 60, then
`min(100,60+ln(m_std/m))`. A positive count when `m_std=0` earns zero. Counts at
least `2*m_std` necessarily earn zero and are rejected without processing an
unbounded operation stream. Thus every potentially positive answer requires
fewer than 5,888 operations on these tests, and intermediate values cannot
overflow the 64-bit representation. Any `Yes` on a stored impossible test gets
zero.

## Validation and remaining limits

Run the reproducible standard-library test suite with:

```sh
python3 tests/run_checkers.py /path/to/input_directory --compile
```

The suite checks score values against independent formulas, malformed and
noncanonical tokens, trailing content, tolerance boundaries, impossible and
zero-cost cases, every small parenthesis pattern up to five pairs, random
literal parenthesis transformations, random polygon-SAT geometry, random
range-addition/LIS and swap simulations, and constructed outputs on the official
inputs. It includes the owner's multiplicative function, a 2,048-element XOR
construction, all official square grids, 4,096 sphere centers, 200,000 bracket
operations over a 200,000-character string, large graph selections, full Jerry
swap schedules, and oversized/binary output files. Each checker subprocess is
limited to 10 CPU seconds, 20 wall seconds, and 256 MiB of address space.

Validation completed successfully: all ten sources compiled with
`-O2 -std=gnu++17 -Wall -Wextra`, and 3,796 checker invocations passed (3,746 in
the main run plus 50 additional mixed-operation/XOR stress cases). All 79
reference files and all ten local header copies were audited. The slowest
observed checker call on this host was approximately 0.10 seconds wall time;
the enforced resource limits, rather than this machine-dependent timing, are
the acceptance criterion.

The original official parenthesis targets and possible sequence-transformation
instances are not solved as a prerequisite for grading; their semantics are
tested with independently constructed source/target pairs and operation traces.
No heuristic validity checks or scoring approximations remain. The intentional
limitations are the documented output/token caps, floating-point interpretation
and tolerances, official-size bound for problem 48, and expected rather than
worst-case logarithmic performance of the parenthesis treap.
