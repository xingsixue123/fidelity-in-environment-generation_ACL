# Checker decisions

All ten checkers are implemented in C++17. Compile each `checkers/<id>/check.cpp`
with its adjacent `common.hpp`, using the command in the task. Each invocation
takes input, contestant-output, and reference paths and ends with
`POINTS <number>` in **0–100**, printed to twelve decimal places. The task's
points interface takes precedence over statements that describe reporting P/100.

## Missing comparison data and completeness

The supplied directory contains statements, limits, and `.in` files only. There
are no answer files, recorded packing tables, or reference solutions. Problems
42, 48, 83, 111, 183, 207, and 247 need such data. Their `.ref` files therefore
contain **locally generated replacement comparisons**, backed by actual feasible
witnesses. These are deterministic constructions/heuristics, not claims of
optimality or reconstructions of the original judge's values.

**Calibration limitation:** these seven problems cannot reproduce scores against
unavailable historical references. Problem **42 is specifically imperfect** with
respect to its instruction to use the recorded n<=100 comparison: that table
cannot be inferred from the inputs. It uses the documented constructive
replacement below, while preserving the required recursion for larger n. No
checker is missing or a placeholder. Problems 27, 205, and 229 need no reference
files and implement their stated scoring directly. All feasibility checks are
implemented independently of the reference heuristics.

`REFERENCE_MANIFEST.json` records every generated reference, the corresponding
input hash, and the hash of its construction witness. Reproduce everything with:

```sh
python3 tools/build.py
python3 tools/generate_refs.py /path/to/input-directory
python3 tools/test_checkers.py /path/to/input-directory
```

The generators use only the supplied inputs, C++17, and Python's standard
library. Witness outputs are generated under `.build/witnesses/`; they are not
needed during grading. There are 79 reference files. Checkers never invoke the
generators or read the input directory at a hardcoded location.

## Shared parsing and failure behavior

- Treat ASCII whitespace uniformly; line breaks are not significant, even where
  a statement says one item per line. Require the exact number of fields and
  reject trailing non-whitespace. Accept optional integer signs and leading zeros.
  Reject decimal/exponent notation in integer fields and signed-64-bit overflow.
- Real fields use C/C++ `strtod` syntax, including scientific and hexadecimal
  floating literals. Parse the entire token and reject NaN and infinities.
  Finite subnormal results and underflow rounded to zero follow double parsing.
- Stream contestant output. A token may contain at most 256 bytes; the total
  parsing budget is 64 MiB, including whitespace. Exceeding either budget earns
  zero. These explicit limits exclude excessively padded otherwise valid output,
  but comfortably exceed conventional outputs for every supplied input. They
  prevent huge tokens or arbitrarily long trailing whitespace from exhausting
  memory or CPU. Missing files and malformed/missing fields earn zero.
- Reject infeasible outputs before awarding points. An early zero is allowed
  when the count alone proves that every possible completion scores zero; in
  particular, problem 247 does not replay such an unbounded operation stream.
- Use natural logarithms with coefficient **1**, not 100. Clamp final scores to
  [0,100]. Zero minimization objectives earn 100 only where stated and only after
  validation. Empty maximization solutions do not get a perfect-score exception.
- Inputs and generated reference files are trusted organizer data. No reference
  is inferred from the contestant output. Contestant program time/memory usage
  cannot be reconstructed from its output; enforcement of those limits belongs
  to the runner. The checkers themselves are tested under 10 CPU seconds, a
  20-second wall timeout, and 256 MiB address space.

## 27 — rectangle-free grid

Require exactly k distinct, in-range cells. Group cells along the larger grid
dimension and record unordered pairs from the smaller dimension; a repeated pair
is exactly a forbidden rectangle. The smaller dimension is at most 316 on these
constraints. Even adversarial dense output is rejected as soon as a pair repeats,
without enumerating quadratically many rectangles.

Compute `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` in extended precision before
taking the floor. Apply `100*k/(1.5*U)` through 60 points, then
`min(100,60+ln(k/(0.9*U)))`. The empty set is valid and earns zero. No reference.

## 42 — rotated unit squares

Require a positive finite L, exactly n center/angle triples, and `0<=angle<180`
without an angle tolerance. Interpret the ambiguous signed non-overlap distance
as convex-polygon penetration depth: apply the separating-axis theorem on the
four unit edge normals. Accept a pair if some axis has penetration at most
`1e-7`; touching is allowed. All axes are normalized by construction. Containment
uses the axis-aligned extent `(abs(cos(angle))+abs(sin(angle)))/2` and permits an
outward violation of at most `1e-7`. Parse doubles as specified, and use long
double trigonometry/projections to avoid adding avoidable numerical error. There
is no extra relative tolerance or score tolerance.

A sweep over x and an ordered index over y restrict comparisons to centers
within sqrt(2) on both coordinates. Valid unit squares have bounded local
density; overlapping clusters fail promptly. This handles 100,000 squares
without all-pairs testing. Boundary distances are computed by subtraction
before comparisons, so an enormous L cannot hide a square centered on its wall.

For perfect-square n, award exactly 100 if `L<=sqrt(n)+1e-12`, otherwise zero,
after geometry validation. For non-square n, `.ref` contains one real, s(n).
Use `60*s/L` when L>=s, otherwise `min(100,60+ln(s/L))`.

**Replacement base comparisons:** for each required base n<=100, compare an
integer-grid packing with rotated unit lattices. Search angles 0 through 45
degrees in half-degree steps and translations with each lattice component in
{0,1/4,1/2,3/4}. Select the n lattice centers with smallest maximum coordinate
magnitude and use their enclosing square. Every candidate consists of translated
and rotated unit grid cells and is feasible. The best construction supplies
s(n). For n>100, use **exactly** `s(n)=2*s(ceil(n/4))` recursively; four translated
copies give a witness at each level, discarding excess cells. This does not
replace the large-n rule with `ceil(sqrt(n))`. The unavailable historical base
table remains the calibration limitation described above.

## 48 — spheres in a cube

Require exactly n triples and finite coordinates in `[-1e-12,1+1e-12]`. The
explicit coordinate-tolerance sentence takes precedence over the later shorthand
that says coordinates must be inside the cube. Do not snap coordinates into the
cube. A tolerated outward coordinate makes the usable radius zero rather than
negative. Coincident centers and centers on faces are valid with radius zero.

Recompute the minimum face distance and all pairwise Euclidean distances using
IEEE double arithmetic. There is no relative geometric tolerance. O(n^2) is
appropriate for the supplied n<=4096, as specified in the statement.

`.ref` contains `B R`. Set B to the simple cubic baseline
`1/(2*ceil(cuberoot(n)))`, computing the integer cube root exactly. Obtain R from
the best of the cubic construction, an even-parity face-centered cubic lattice,
and (for n<=8) all n-element subsets of the cube's eight corners. Scale and
translate each configuration to balance face clearance against nearest-center
distance. Recompute R from the serialized witness, including double rounding.
Consequently R can be a few ulps below the ideal B; the prescribed degenerate
test explicitly handles this case.

If `R<=B+1e-15`, award 60 exactly when `rho+1e-18>=R`, else zero. Otherwise use
`60*max(0,(rho-B)/(R-B))` through 60 and `60+ln(rho/R)` above it, capped at 100.

## 83 — completely multiplicative signs

Require exactly n integer signs, f(1)=1, and check
`f(i)=f(spf(i))*f(i/spf(i))` for every i>=2, using smallest prime factors.
This is sufficient for complete multiplicativity on every product within the
printed domain, and the prime assignments extend to a completely multiplicative
function on all positive integers. Compute every prefix sum and its maximum
absolute value M. No sampling is used.

`.ref` contains positive integer R. Construct the multiplicative character modulo
3 away from factors of 3: strip those factors, assign +1 to residue 1 and -1 to
residue 2, and try both choices f(3)=+1 and f(3)=-1. Keep the function with the
smaller maximum prefix sum. The supplied million-element case gives **R=7**.
Score `60*R/M` for M>=R and `60+ln(R/M)` for M<R, capped at 100. M cannot be zero.

## 111 — distinct pairwise XORs

Enforce `m>=floor(sqrt(n/2))`, distinct elements in [1,n], and uniqueness of all
unordered pair XORs. An exact integer correction makes the square-root bound
independent of floating rounding. The contradictory note that any sufficient
set is accepted means feasibility; the explicit Scoring section still rewards
larger valid sets.

Let D be the least power of two strictly greater than n. There are only D-1
nonzero XORs, so reject `m*(m-1)/2>D-1` before allocating or enumerating pairs.
Use byte arrays over [0,D) to validate elements and XORs within memory limits.

`.ref` contains positive integer R, the size of a validated construction.
Construct the graph `(x,x^3)` in GF(2^11) and GF(2^12), using binary irreducible
polynomials 0x805 and 0x1053. The cubic map is APN, hence each graph is a Sidon set
under XOR. Translate each graph by XOR 1 to exclude zero, filter to [1,n], and
keep the larger set. The generator also explicitly checks every pair XOR and
the size minimum. Score `60*m/R` up to R, then `60+ln(m/R)`, capped at 100.

## 183 — maximum independent set

Require exactly N bits and check every input edge. Repeated edges add no new
constraint and are harmless. The empty independent set is valid and earns zero.

`.ref` contains positive integer R. Deduplicate adjacency lists for generation,
then run 24 residual-minimum-degree greedy constructions. The first breaks ties
by vertex number; the rest use deterministic MT19937 seed 183. Selecting a vertex
removes it and all its neighbors, updating surviving degrees. Keep the largest
witness and verify every edge. Score `60*K/R` through 60, then `60+ln(K/R)`,
capped at 100. The reference is a feasible heuristic, not an asserted optimum.

## 205 — parenthesis sequence transformation

Follow the four formal rewrite patterns literally. At the given zero-based
start, their required opening delimiters and matching closing delimiters
uniquely determine A, B, and C, which may be empty. Reject an inapplicable pattern.
For insertion permit positions 0 through the current length, including append;
for deletion require an actual adjacent `()` at x. Enforce Q<=3n and at most two
uses each of operations 5 and 6. Compare the entire final sequence with s2.
The statement's example is accepted.

Use an implicit randomized treap with size, bracket sum, and minimum-prefix-sum
aggregates. Matching parentheses and cutting/reassembling substrings take
expected O(log n) per operation; no string-length scan occurs per rewrite.
Random priorities affect only performance, not interpretation or scoring.

After a successful transformation, Q=0 earns 100. Otherwise use
`60*max(0,(3*n-Q)/(1.1*n))` through 60, then
`min(100,60+ln(1.9*n/Q))`. No reference file.

## 207 — sorting with Jerry

Read 0<=R_rounds<=M and exactly that many index pairs, followed by the claimed
integer V. In each round apply Jerry's swap first, then the submitted swap.
Allow equal endpoints. Recompute energy and V in signed 64-bit integers, which
cover the maximum possible value under the constraints. Require the claim to
equal the recomputed V and the final array to be sorted. This also validates
zero rounds or zero energy before awarding their 100-point exception.

`.ref` contains integer `B H`, read for scoring as doubles. B comes from using all
M rounds and an ascending-order value-transposition sorting construction. To
construct a witness for R rounds, first apply the R Jerry swaps alone, factor
the resulting permutation into sorting swaps of **values**, and perform those
value swaps at their current positions during the actual rounds. Position swaps
and value relabelings commute. Fill unused rounds with dummy swaps.

Find the minimum feasible R by binary search on `N-number_of_cycles<=R`. Try
that R, 1.25R, 1.5R, 2R (integer-rounded down and capped by M), and M, using
ascending, descending, and two shuffled fixation orders with seed 207. H is
the smallest validated V found, including the baseline candidate, so B>=H.
The provided cases all have B>H>0. These values are heuristic comparisons.

For V>0 and B>H apply `60*max(0,(B-V)/(B-H))` through 60, then
`min(100,60+ln(H/V))`. The statement leaves B=H undefined: choose the ordinary
minimization curve with reference H if H>0, and zero for positive V if B=H=0.
For H=0<B, the lower expression is defined and never exceeds 60 for positive V.

## 229 — ten interval additions and LIS

Require the claimed length and exactly ten nonempty inclusive intervals with
integer additions in [-x,x]. Repeated intervals and zero additions are allowed.
Apply them with a 64-bit difference array, then recompute the **strict** LIS by
lower_bound patience sorting. Equal values do not extend the LIS. Require the
claimed length to equal the actual resulting LIS; it need not be globally
optimal. Temperatures can leave the original input range and are not clamped.

Award `100*len/n` through 60, then `min(100,60+ln(len/(0.6*n)))`. No reference.

## 247 — integer-sequence transformation

Accept the exact words `Yes` and `No`. For N=2, the only reachable arrays are A
and `(A2-1,A1+1)`, since the sole operation is an involution. For N>=3, equal
sums are necessary and sufficient. To see sufficiency, with i<j<k the sequence
`(i,k),(j,k),(i,k)` swaps entries i and j without changing their values, and
following it with `(i,j)` transfers one unit from i to j. An analogous sequence
works on j and k. Reversing these sequences reverses the transfers; the first
and last entries can transfer through an intermediate entry. Thus any
equal-sum integer arrays are connected. Correct `No` earns 100; incorrect `No`
earns zero.

For `Yes`, require nonnegative m and 1<=i<j<=N. Update both endpoints using their
old values. Intermediate entries may be negative or exceed 100: the statement's
value constraints are for input arrays only. Compare the full final array with B.

`.ref` contains m_std, or -1 for an impossible instance. The generator first
chooses direct operations that strictly reduce total absolute error, with a
limit of 3N greedy steps, then finishes exactly using the four/eight-operation
unit transfers above. It simulates the resulting witness. Impossible inputs are
recognized exactly; they do not need m_std during checking.

Successful m=0 earns 100. With m_std=0, any positive m earns zero. With positive
m_std, m>=2*m_std is provably zero-scoring, so return zero without replaying an
arbitrarily long submission. Otherwise use
`60*(2*m_std-m)/m_std` through 60, then
`min(100,60+ln(m_std/m))`.

## Validation

`tools/test_checkers.py` tests valid constructions, invalid feasibility, truncated
and malformed output, overflow, extra tokens, excessive output, score bands,
zero-objective rules, exact targets, geometry tolerance boundaries, and rotated
contacts. It compares random bracket rewrite sequences with an independent
ordinary-string simulator. Every generated witness is checked on its official
input, alongside feasible grid/LIS constructions and checks on the official
bracket inputs. Full-size synthetic tests include 100,000 rotated-square slots
and 299,998 bracket operations on 200,000 characters. All checker subprocesses
run with the stated resource limits. `VALIDATION.json` records the final test
count and timings; generation and testing tools are not grading dependencies.

Final verification: all **499 checker calls passed**, all ten checkers compiled
without warnings, and all 79 generated reference witnesses earned their
expected scores. The slowest measured checker call was the full-size bracket
replay, at approximately 0.245 seconds wall time in this environment.
