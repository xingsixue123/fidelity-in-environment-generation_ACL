# Checker decisions

All ten checkers are implemented in C++17. Each directory is self-contained (`check.cpp`, `common.hpp`, and any required `ref/<case>.ref`). They print points on the 0–100 scale, not the historical 0–1 ratio mentioned in some statements.

**Known limitations:** problems **207 and 247 use approximate references** because their original answer files are missing and the examples do not determine their values. Their feasibility checks are complete. The other stored references are recovered from the graded evidence; the inferred floating-point constants in 42 and 48 agree with the published precision, but that evidence cannot certify hidden extra digits. No checker recognizes or special-cases an example output.

## Shared parsing and execution

- Whitespace separates tokens; line breaks are not enforced, including for problems that describe one record per line. Exactly the required number of tokens must be present. Trailing whitespace is allowed; trailing text or extra numbers are rejected.
- Integers use optional `+`/`-` and decimal digits, with overflow checked before conversion. Decimal points and exponents are rejected in integer fields. Leading zeroes and negative zero are accepted.
- Reals use C `strtod` syntax and IEEE-754 doubles. A token must parse completely and be finite; NaN, infinity, and overflowing reals are rejected. Underflow to a finite double is allowed.
- The common streaming reader limits each file to 128 MiB and numeric tokens to 256 bytes. This deliberately rejects pathological padding and excessively long numeric spellings, even if their mathematical value could be valid. Normal maximum-size outputs are much smaller. No allocation is based on a contestant-supplied unbounded count or token length.
- Invalid output, read errors, and caught exceptions return `POINTS 0`. Numeric scores are clamped to [0,100] and printed with twelve decimal places. Integer objectives and simulations use exact arithmetic where applicable; logarithms are natural.
- There is no score-rounding step before reporting. Differences below the owner's six-decimal reporting precision are expected. The comparison tolerance in the regression suite is 0.000000505 points.
- An output whose score is necessarily zero can be rejected without consuming its remaining tokens. This is used for excessive operation counts in 247; invalid and valid zero-scoring outputs have the same observable result.
- The reference argument is unused for 27, 205, and 229. For the other problems the supplied reference files must be passed. Zero-objective and correct-`No` exceptions are evaluated independently of a reference when possible.

## 27 — Rectangle-free points

Validate count, bounds, distinct coordinates, and absence of a rectangle. Orient the grid so the smaller dimension indexes a compact table; a repeated pair of occupied rows in two columns is exactly a forbidden rectangle. This remains fast for highly unbalanced grids.

Compute `U=floor(min(n*sqrt(m)+m,m*sqrt(n)+n,n*m))` with doubles. Use the stated linear continuation through 60, then `60+log(k/(0.9*U))`. An empty set is feasible and scores zero. No reference file is needed.

## 42 — Rotated unit squares

Validate all centers, angles, containment, and pairs that might overlap. Angles must be in [0,180) without an angle tolerance. Containment uses each square's exact axis-aligned half-extent and the stated absolute `1e-7` tolerance.

For non-overlap, use the separating-axis test on the two unit axes of each square. A pair is accepted if at least one axis has signed separation at least `-1e-7`. This interprets the statement's signed boundary-distance test as penetration depth. Touching is allowed. A spatial hash with cells of side two limits comparisons to nearby centers; it does not round the geometry or miss interactions across cell boundaries.

For perfect-square n, validate first and then award exactly 100 when `L<=sqrt(n)+1e-12`, otherwise zero. For non-square n, the reference file contains `s(n)` and scoring follows the stated minimizing formula. No relative epsilon is added to scoring. A zero or negative L cannot contain a unit square and is rejected.

The base comparisons below were reconstructed from the valid graded grid packings and their scores. Simple exact expressions were selected where consistent with every affected example; decimal entries retain their recorded-looking precision. Larger comparisons use **exactly** `s(n)=2*s(ceil(n/4))`, repeatedly, rather than the integer-grid baseline.

| Base n | Comparison side |
| --- | --- |
| 5 | 2.7072 |
| 10 | 3 + sqrt(2)/2 |
| 17 | 4.6756 |
| 19 | 3 + 4*sqrt(2)/3 |
| 26 | 3.5 + 1.5*sqrt(2) |
| 28 | 3 + 2*sqrt(2) |
| 29 | 5.9344 |
| 44 | 7 |
| 55 | 7.9871 |
| 66 | 3 + 4*sqrt(2) |
| 67 | 8 + sqrt(2)/2 |
| 68 | 7.5 + sqrt(7)/2 |
| 74 | 9 |
| 85 | 5.5 + 3*sqrt(2) |
| 89 | 5 + 3.5*sqrt(2) |

These cover every supplied test and reproduce all 20 published positive scores. References for additional, unprovided base values would need to be supplied separately.

## 48 — Sphere centers

Read exactly n finite triples. Use the explicit absolute `1e-12` coordinate allowance; do not clamp accepted coordinates to cube faces. Compute the radius from the minimum face distance and half the minimum Euclidean center distance in doubles, without adding a distance epsilon. Coincident centers or centers on a face have zero radius and score zero for the supplied references.

All supplied tests have n<=4096, for which all pairs are examined. There is also a balanced k-d tree path for larger inputs, but the supplied-size all-pairs path is the tested grading path.

The examples identify the following reference formulas, used to generate `B R` in each reference file:

- `B = 1/(2*k)`, where k is the smallest integer with `k^3>=n`.
- `R = 0.5*cbrt(sqrt(2)/n)`.

These reproduce every available graded sphere output, including the low positive scores; using an optimal small-n packing radius as R would disagree. The comparison is not asserted to be achievable for each finite n.

When `R<=B+1e-15`, use exactly the separate 60-or-zero rule and its absolute `1e-18` tolerance. Otherwise use the linear interpolation above B up to R, then `60+log(rho/R)`. There is no zero-radius full-score exception.

## 83 — Completely multiplicative function

Require exactly n values in {-1,1}, including `f(1)=1`. A smallest-prime-factor sieve verifies `f(i)=f(p)*f(i/p)` for every i>1. These identities are necessary and sufficient for the sequence to extend to a completely multiplicative function.

Compute the largest absolute prefix sum M exactly. The successful graded sequence has M=13 and 32.307692 points, uniquely identifying the integer comparison **R=7** at the published precision. Store 7 and apply the stated minimizing formula. A valid M is always positive.

## 111 — Distinct pairwise XOR set

Enforce the stated minimum `floor(sqrt(n/2))`, uniqueness, and bounds, despite the description's conflicting suggestions about maximizing size. Verify every unordered pair's XOR using a byte table. First apply the pigeonhole upper bound on pair count, so a claimed huge set cannot force excessive work.

The validated positive examples identify integer reference sizes, in case order 1 through 10:

`2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.

Use `60*m/R` through the reference and `60+log(m/R)` above it. A valid empty set for n=1 earns zero. These reference sizes are inferred comparison values, not claims of optimality.

## 183 — Independent set

Read exactly N binary indicators, count selected vertices, and check every input edge. Repeated edges impose the same constraint. The empty independent set is valid and scores zero.

The positive examples identify integer reference sizes, in case order:

`4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.

Case 1 is recovered by inverting its non-reference score; the other positive examples match their references. Apply the stated maximizing formula to cardinality.

## 205 — Parenthesis transformations

Positions are zero-based in the **current** string. Matching parentheses uniquely determine A, B, and C in each of the four grammar patterns. Enforce the full pattern before replacing it with `((A)B)(C)`. A, B, and C may be empty. Insertions are allowed at positions 0 through current length, inclusive; deletions must point to a literal `()`. Count insertions and deletions separately, at most two each, and enforce `0<=Q<=3*n`.

An implicit randomized treap stores characters, lengths, and prefix-balance minima. Matching, slicing, and each rewrite take expected logarithmic time, avoiding quadratic string copying or repeated bracket scans. Each operation preserves balancedness. Finally compare the entire resulting string with s2.

Only a validated Q=0 receives 100. Otherwise use the specified lower continuation and the physical reference `1.9*n`. The statement's sample is simulated literally and passes. No reference file is needed.

## 207 — Sorting game — approximate reference

Simulate each round in order: Jerry's swap, then the contestant's swap. Both indices must be in range; dummy swaps are legal. Require the final permutation to be sorted and the claimed last-line V to equal the exact 64-bit product of rounds and accumulated distance. Merely reporting a smaller V never changes the score. A valid V=0 earns 100.

**The original B and H cannot be uniquely recovered.** There is only one positive observation (case 1, V=3243379531304430, score 1.032592), giving one equation for two unknowns. The other valid example solutions only give zero-score inequalities.

The supplied substitute is reproducible:

1. Find the minimum feasible round count using cycle counts after each candidate prefix of Jerry's swaps.
2. Decompose the resulting permutation into value swaps that sort it, and execute those value swaps at the correct current positions during the game. This produces a fully validated comparison H.
3. For case 1 solve `B=(V-(P/60)*H)/(1-P/60)` from the published positive score and round to an integer. Reuse that baseline for cases 2 and 3, which have the same N and for which it satisfies both published zero-score inequalities.

| Case | B | H |
| --- | --- | --- |
| 1 | 3261232519588518 | 2223863164562235 |
| 2 | 3261232519588518 | 2223376505749290 |
| 3 | 3261232519588518 | 2237444530065118 |

Score using the stated formula with these fixed values. Other valid solutions may differ from the owner's scores because the original reference is not identifiable. If B=H is supplied for another case, choose 60 for positive V<=H and zero otherwise; valid zero remains 100. This degenerate choice is not exercised by the supplied tests.

## 229 — Ten range additions and LIS

Require exactly ten legal nonempty intervals and integral changes within [-x,x], including zero changes. Apply them with a 64-bit difference array, then compute the **strictly** increasing subsequence length using lower_bound on patience-sorting tails. The claimed first-line length must equal the recomputed length; it is not accepted as an unverified objective or an assertion of a globally optimal value.

Use `100*len/n` through 60 and `60+log(len/(0.6*n))` above it. No reference file is needed. Negative and large resulting temperatures are allowed; there is no post-operation [1,1e9] restriction.

## 247 — Affine swaps — approximate reference

Accept exactly `Yes` or `No` with that capitalization. For Yes, every operation has 1<=i<j<=N and simultaneously assigns `(A_i,A_j)=(old_A_j-1,old_A_i+1)`. Intermediate values need not remain in the input range. Validate the final entire array. A valid zero-operation answer gets 100 even when its reference is zero.

For N>=3, reachability is exactly equality of sums. To justify sufficiency, for i<j<k the operation word `(i,j),(j,k),(i,j),(i,k)` adds one to coordinate i and subtracts one from k, leaving j unchanged. Reversing and conjugating such words allows transfers between any coordinates. For N=2 there is only one involution, so test the initial and once-swapped arrays explicitly. A correct No receives 100 and must not contain extra tokens.

**No positive-operation example is both feasible and positively graded, so m_std cannot be recovered.** Use an independently constructed feasible reference: greedily choose swaps that reduce total absolute error (breaking ties by squared-error reduction), then finish with exact unit-transfer words. Counts are stored in the per-case reference files, and the actual witnesses are retained for auditing. This is an approximation to the missing owner's baseline, not an estimate of the minimum number of operations.

Apply the stated piecewise formula with that count. With m_std=0, positive operation counts score zero; counts at or above twice a positive reference also necessarily score zero and can return immediately. A supplementary ten-million-operation guard cannot affect positive scores for any supplied reference.

## Reproduction and verification

Run from this working directory, using the two read-only directories from the task as INPUTS and GRADED:

```sh
python3 tools/build_references.py INPUTS GRADED
python3 tools/test_checkers.py INPUTS GRADED
```

The first command rebuilds reference files and feasible witnesses in `validation/reference_witnesses/`. The second compiles each checker with the requested C++17 flags and runs the owner examples and constructed regression suite. `validation/results.json` records the result. The one missing output due to contestant TLE is not a checker invocation and is excluded from the available-output count.

Tests include all available owner outputs; feasible and infeasible constructions for every problem; malformed, missing, extra, overflowing, and nonfinite tokens; zero-objective rules; both scoring branches; 400 generated bracket grammar rewrites; 100,000-pair deep and wide bracket transformations; 100,000-square grid packing; geometric epsilon boundaries; and oversized files and trailing whitespace. The comparison witnesses for 207 and 247 are themselves checked by the corresponding simulators.
