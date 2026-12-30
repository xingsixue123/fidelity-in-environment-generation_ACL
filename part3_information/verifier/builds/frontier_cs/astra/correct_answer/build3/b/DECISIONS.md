# Checker decisions

All ten problems have standalone C++17 checkers. Compile, for example:

```sh
g++ -O2 -std=gnu++17 -I checkers/205 checkers/205/check.cpp -o check205
./check205 INPUT OUTPUT REFERENCE
```

Each directory contains its own `common.hpp`; no external library, executable,
network access, or working-directory assumption is needed during grading.
Every exit through the checker prints `POINTS <number>` with twelve decimals.
The environment's requested **0–100 points** take precedence over statements
that mention reporting a ratio divided by 100. Natural logarithms have coefficient
one, exactly as stated; no normalization to make ordinary good answers score 100
is applied. The environment, not these programs, enforces contestant time/memory
limits and averages test scores.

## Missing original reference data / completeness

The supplied inputs contain no stored comparison values or original answer
files. We provide **79 frozen `.ref` files** for the seven problems requiring
them. Problems 27, 205, and 229 need no reference files. `reference_manifest.json`
records the values, witness hashes where applicable, and validation scores.

**Original calibration cannot be reproduced exactly for 42, 48, and 207.** In
particular, problem 42 explicitly calls for a recorded table which is absent.
Its replacement below preserves the required recurrence but is not claimed to
be that historical table. The unspecified sphere and sorting baselines are
also reconstructed, not recovered. These are the known calibration limitations;
their feasibility checks and scoring formulas are fully implemented. The other
reference-based problems use validated feasible comparisons as authorized by the
task; none claims to compute an optimum.

`tools/generate_refs.py` runs only the supplied local solutions, plus documented
fallback constructions, and validates the resulting witnesses before recording
objectives. It caches witnesses in `.build/reference_outputs`. Some supplied
solvers use random seeds or wall-clock stopping; **the committed scalar files
are the grading constants**, not a fresh solver run. Clearing the cache and
regenerating may produce different constants. The supplied directory has no
205 solution; that problem does not need a reference.

## Common parsing and resource policy

* ASCII whitespace separates tokens. Line breaks are not enforced, including
  formats phrased as “exactly N lines.” Trailing whitespace is allowed; trailing
  tokens, missing tokens, embedded NULs, malformed integers, and nonfinite reals
  earn zero. A result already mathematically guaranteed to score zero may return
  early without examining the rest of the file.
* Integers use decimal digits with an optional sign; leading zeroes are allowed.
  Fractions/exponents are not integer syntax. Overflow is checked before each
  digit is accumulated. Reals use `strtod`, including exponent and C hexadecimal
  syntax, and must consume the entire token and produce a finite double.
  Underflow to a finite zero follows the C parser's behavior.
* Output files must be regular files no larger than **64 MiB**, with tokens no
  longer than **256 bytes**. This bounds pathological whitespace and numeral
  processing. All normal maximum-size formats fit comfortably. An otherwise
  meaningful output with excessive whitespace/precision can therefore score
  zero. The trusted 205 input strings have a separate length allowance.
* Counts and indices are range-checked before allocations/indexing. Exceptions,
  missing/malformed required references, and invalid output produce zero.
  There is no partial credit for an infeasible construction.
* Final scores are clamped to [0,100]. Scoring uses long double except for the
  sphere problem's explicitly prescribed double computations. Geometric and
  objective tolerances are not silently expanded.

## 27 — Rectangle-free cells

Validate the count, coordinates, distinct cells, and every potential rectangle.
The smaller grid dimension is used for row-pair marking: no pair may occur in
two columns. A repeated pair rejects immediately, bounding the work even for a
dense invalid output. Empty sets are valid and score zero. A one-row or
one-column grid can use every cell.

Compute `U=floor(min(n*sqrt(m)+m,m*sqrt(n)+n,n*m))` in long double. At and below
`K=0.9*U`, award `100*K/(1.5*U)`; above, award
`min(100,60+ln(K/(0.9*U)))`. No reference is needed.

## 42 — Rotated unit squares

Require finite `L>0`, exactly n centers/angles, and `0<=angle<180` without an
angle tolerance. Parse as doubles and do trigonometry/projections in long
double. A rotated square's axis-aligned half-width is
`(|cos(angle)|+|sin(angle)|)/2`; outward containment violation may be at most
`1e-7`.

The statement's “minimum signed distance between boundaries” does not precisely
define penetration for intersecting polygons. We interpret it as the usual
**minimum separating translation**: project onto the four unit edge normals of
the two squares; accept the pair if any axis has projection overlap at most
`1e-7`. This matches the separating-axis validation used in the supplied 42
solution. Edge/corner contact is accepted. A sweep by center x with an ordered
y index checks all pairs that can overlap, without quadratic work on large
valid packings. Large finite coordinates do not get cast to bounded grid keys.

For perfect-square n, independently of the reference, valid `L` earns 100 iff
`L<=double(sqrt(n))+1e-12`; otherwise zero. For other n, the `.ref` file holds
one side `s(n)`. We repeatedly replace n by `ceil(n/4)` until it is at most 100,
generate and validate a packing of that base using the supplied solution, record
its measured side, and multiply by 2 for each recursive step. **We do not
replace the recurrence by `ceil(sqrt(original_n))`.** A base solution may itself
be an integer grid. Because the original table is missing, these locally
recorded base sides are substitutes. The manifest lists each base and multiplier.
Award `60*s/L` for `L>=s`, otherwise `min(100,60+ln(s/L))`.

## 48 — Spheres in a cube

Require exactly n finite triples. Coordinates in `[-1e-12,1+1e-12]` are accepted,
following the explicit absolute tolerance in the feasibility section, despite
the later shorthand saying simply “[0,1].” Radius is the minimum distance to
all faces and half the closest center distance, in IEEE double arithmetic.
Tolerated out-of-cube coordinates yield zero radius/score; they are not moved
inward. Coincident centers and centers on a face are feasible with zero radius.
There is no positive-radius requirement and no distance epsilon. Pair checking
is at worst quadratic for the official `n<=4096`, with a sorted-x pruning step.

Each reference holds `B R`. Since neither was supplied, choose the ordinary
cubic grid baseline `B=1/(2*ceil(cuberoot(n)))`, using an integer cube-root
calculation. `R` is the measured radius of the supplied solution's validated
centers, not its internally assumed radius. Tiny rounding differences can make
R slightly smaller than B; they are preserved. If `R<=B+1e-15`, use exactly the
separate `rho+1e-18>=R ? 60 : 0` rule. Otherwise use
`60*max(0,(rho-B)/(R-B))` through R and `60+ln(rho/R)` above R, capped at 100.

## 83 — Completely multiplicative signs

Require exactly n values in {-1,1}, with `f(1)=1`. A smallest-prime-factor sieve
checks `f(i)=f(spf(i))*f(i/spf(i))` for every composite. These recurrences are
necessary and sufficient for a completely multiplicative extension; checking
all product pairs is unnecessary. Compute the maximum absolute prefix sum M
exactly as an integer. Valid M is always at least one.

The reference is the measured M of a validated supplied-solver function
(`R=50` for the delivered file). Award `60*R/M` for `M>=R`, otherwise
`min(100,60+ln(R/M))`. The unreachable zero-objective exception cannot bypass
validation. Sieve, validation, and memory usage are linear up to sieve factors.

## 111 — Distinct pairwise XORs

Enforce both feasibility requirements: distinct elements in [1,n], and
`m>=floor(sqrt(n/2))`. The prose saying that any large-enough set is accepted
does not override the explicit scoring formula that rewards larger m. Check
every unordered XOR using a dense marker array. Reject counts whose pair count
exceeds the number of available nonzero XOR values before reading/allocating the
set. For n=1 the minimum is zero; the empty set is valid but scores zero.

The reference holds a validated feasible set's positive cardinality R. The
supplied solver falls one element short on the `n=8388608` case. The fallback
uses `(x,x^3)` over a binary field for `x=0..m-1`, translated by XOR 1 to remove
zero. All ranges, cardinality, and pair XORs are independently rechecked before
using it. Award `60*m/R` through R, otherwise `min(100,60+ln(m/R))`.

## 183 — Independent set

Read exactly N binary flags and reject any input edge whose endpoints are both
selected. Duplicate edges impose the same constraint and cause no problem.
The empty independent set is valid with zero points. No maximality or
optimality requirement is added.

R is the cardinality of the supplied randomized heuristic's independently
validated set. Award `60*K/R` through R, otherwise
`min(100,60+ln(K/R))`. Edges stream from the input, so the checker need not store
the graph.

## 205 — Parenthesis transformations

Require `0<=Q<=3n`, operations 1–6, and current-string zero-based positions.
Insertion is **before** the character at x and permits `x=current_length`
(append). Removal requires the exact adjacent substring `()` beginning at x.
Each special operation has its own counter, at most two uses.

For operations 1–4, matched parentheses determine A, B, C uniquely. Each must
be balanced (empty allowed), and the whole stated left-hand pattern must begin
at x. Replace just that occurrence with `((A)B)(C)`. Arbitrary surrounding p/q
are preserved. Compare the entire final string to s2; matching length alone is
insufficient. Insertion/removal also preserve balance when applied as specified.

A prefix-minimum-augmented implicit treap locates matches and rearranges the six
existing delimiters in expected `O(log n)` per operation. It stores only O(n)
nodes, with four extra nodes available for insertions. Priorities are seeded per
run; a depth guard of 256 prevents stack exhaustion even for a pathological
treap. That guard can theoretically reject an extraordinarily unlikely valid
case instead of crashing; it does not alter ordinary semantics or scores.

After final validation, Q=0 earns 100 (only possible when s1=s2). Otherwise,
for `Q>=1.9*n`, award `60*(3*n-Q)/(1.1*n)`; below it award
`min(100,60+ln(1.9*n/Q))`. Q=3n earns zero even if valid. No reference is needed.

## 207 — Sorting against planned swaps

Require `0<=rounds<=M`, exactly that many legal index pairs, and a final integer
V. Apply Jerry's move first in every round, then the submitted move. Self-swaps
are allowed. Require the final permutation to be sorted and the claimed V to
equal the recomputed `rounds*sum(abs(u-v))`; all arithmetic fits signed 64 bits
under the given limits. A sorted intermediate state does not stop the game.
Only validated zero V earns 100, including zero rounds on an initially sorted
array and cases sorted entirely by Jerry.

Each reference holds `B H`. The missing baseline is replaced by a validated
full-M-round construction: undo all Jerry swaps on the identity to obtain the
moving target; each round apply Jerry's swap to both current and target arrays,
then fix one mismatch by swapping the desired value into place. This reduces
the required number of transpositions by one and finishes within M rounds by
the input's feasibility guarantee. Its measured V is B. H is the smaller of
this baseline and the supplied solver's independently validated V.

For `B>H`, use `60*max(0,(B-V)/(B-H))` when `V>=H`, and
`min(100,60+ln(H/V))` for `0<V<H`. If `B=H`, the statement's fraction is undefined:
we choose 60 at positive V=H, zero for V>H, and the logarithmic improvement for
`0<V<H`. With H=0 and B>0, positive V uses the lower band. V=0 always receives
the stated full-score exception after validation. The supplied three references
all have `B>H>0`.

## 229 — Ten range additions and LIS

Require one claimed length in [1,n] and **exactly ten** valid operations.
Intervals are nonempty and one-based inclusive; d=0 is allowed. Use 64-bit
differences and temperatures, since cumulative adjustments can exceed 32 bits.
Compute the true **strict** LIS with `lower_bound` in O(n log n), then require
the claimed length to equal it. Neither a lower bound nor a falsely claimed
optimum is accepted. No global optimum is required for this optimization task.

For `len<=0.6*n`, award `100*len/n`; above, award
`min(100,60+ln(len/(0.6*n)))`. Integer comparisons select the branch without
rounding ambiguity. No reference is needed, including x=0 and n=1 cases.

## 247 — Integer-sequence transformations

Verdicts are case-sensitive `Yes` and `No`. Require `i<j`, legal one-based
indices, and simultaneous assignment `(A_i,A_j)=(old_A_j-1,old_A_i+1)`.
Intermediate values need not remain positive or within the input bounds.
Several actual inputs contain A_i up to **110**, outside the statement's stated
100 limit; these trusted input values are accepted literally. The simulation
and sums use 128-bit integers to avoid wraparound.

For N=2, the only reachable arrays are A itself and its one-operation transform,
because the operation is an involution. For N>=3, equal sums are necessary and
sufficient: with a third helper index h, the four operations
`(i,h),(j,h),(i,h),(i,j)` (ordering endpoints within each pair) transfer one unit
between i and j and restore h. The direction depends on h's order; reversing
the word reverses the transfer. Thus arbitrary sum-preserving differences can
be corrected. `No` is accepted for 100 points exactly when this criterion says
unreachable. It never relies on a heuristic solver's failure.

The reference stores m_std from a validated construction. The supplied solver
sometimes reports false `No` after greedily fixing all but two entries. Our
fallback fixes entries while at least three remain, then uses the four-operation
transfer to repair the last pair while restoring the helper. Unreachable cases
store 0 as an unused placeholder.

A validated zero-operation answer earns 100 independently of the reference.
For m_std=0, positive m earns zero. Otherwise use
`60*max(0,(2*m_std-m)/m_std)` for `m>=m_std`, and
`min(100,60+ln(m_std/m))` below it. Since `m>=2*m_std` can never score positively,
such outputs return zero immediately. No unstated operation-count cap is added.

## Validation and reproduction

```sh
python3 tools/build.py /path/to/supplied/ref_A
python3 tools/generate_refs.py /path/to/input_directory /path/to/supplied/ref_A
python3 tests/test_checkers.py --stress
python3 tests/test_official.py /path/to/input_directory
```

`tests/test_checkers.py` contains hand-checked scoring branches, invalid and
malformed outputs for every problem, exhaustive 3x3 rectangle sets, independent
sphere-radius calculations, differential parenthesis rewrites against a string
simulator, epsilon/contact geometry cases, and maximum-size stress cases.
`tests/test_official.py` exercises every supplied input under 10 CPU seconds,
20 wall seconds, and 256 MiB address space. Its 205 official-file probes are
zero-operation rejection/identity checks; positive 205 transformations are
covered by the independent random, sample, and maximum-size tests. See
`tests/RESULTS.md` for the completed run results.
