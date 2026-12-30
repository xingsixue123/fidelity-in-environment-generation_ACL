# Checker decisions and reference provenance

All ten problems have standalone C++17 checkers in `checkers/<id>/check.cpp`, with a copy of `common.hpp` beside each checker. Compile with the command in the task. No third-party libraries, network access, or files outside the delivered checker directory are needed at grading time. References are supplied for all 79 test cases that need them. Problems 27, 205, and 229 do not need reference files.

## Completeness and limitations

All **317 available owner output files** reproduce the supplied points within **0.000000500001 points**, the rounding uncertainty of the owner's six-decimal grades. The one missing output, problem 48/ex3/case 15, is reported by the owner as a contestant timeout; it is not fabricated or scored as a successful run. All outputs are evaluated by general validity checks and objective calculations; none are recognized by filename, contents, or hash.

**The references for 207 and 247 are imperfect substitutes.** Their original reference values cannot be identified from the supplied statements, inputs, and grades. Their validity checks and scoring formulas are implemented, but scores on other valid solutions may differ from the owner's hidden references. Problem **42 also has inferred comparison constants**, consistent with all examples but not independently certified beyond the available precision. These limitations concern references, not special treatment of example outputs. Details follow below. The other seven problems have fully specified formulas or references recovered consistently from the evidence.

## Common parsing and execution choices

- All formats are token based. Line breaks are interchangeable with other ASCII whitespace, including for problem 183's nominally one-integer-per-line output. Exactly the required number of tokens is accepted; non-whitespace trailing output is rejected. An exception is a provably zero-scoring positive operation count in problem 247, which can immediately return zero.
- Integers use signed decimal syntax, with an optional `+` or `-`. Decimal points and exponents are not integer syntax. Overflow, missing tokens, invalid bytes within numbers, and out-of-range values are rejected before indexing or allocating based on them.
- Real values use C `strtod` syntax, including scientific and hexadecimal floating-point notation. The entire token must parse, and NaN and infinity are rejected. Arithmetic underflow to finite zero is allowed. Negative zero is treated as zero.
- For resource safety, a file is limited to 128 MiB, integer tokens to 32 bytes, and other contestant tokens to 256 bytes. These limits exceed normal representations of every required output. Excessively padded or excessively long numeric representations can therefore receive zero even if their mathematical value would otherwise be valid. Files are streamed, not loaded wholesale. Trusted input bracket strings have a separate 200,000-character allowance.
- Scores are printed as `POINTS <value>` with twelve digits after the decimal point. Values are clamped to [0,100]. Every upper band uses **natural logarithm with coefficient 1**. The output is points, not the normalized ratio mentioned in some statements. Averaging is left to the environment.
- Feasibility precedes all positive scoring, including zero-objective bonuses. Missing/unreadable required files and malformed values return zero. Exceptions are caught. The environment remains responsible for the contestant's own time and memory limits.
- References are trusted organizer files. Their formats are specified below. The supplied test sizes, rather than hypothetical larger inputs absent from this task, determine performance requirements.

## 27 — Rectangle-free grid

The count and all coordinates must be in range, all cells distinct, and no two rows may share the same pair of columns. The grid is transposed internally so that the smaller dimension supplies the column-pair table. Duplicate cells are checked separately. A repeated column pair rejects immediately; this also bounds work on adversarial dense outputs.

`U` is the floor of the minimum of the three expressions in the statement, evaluated in double precision. The score is `100*K/(1.5*U)` through 60, and `min(100,60+ln(K/(0.9*U)))` above that. An empty set earns zero. Dimensions of one and the one-cell grid use the same formula. No reference file is used.

## 42 — Rotatable unit squares

The container side must be positive, and every center, angle, and side length must be finite. Angles obey `0 <= a < 180` exactly. The axis-aligned half-width of each square is `(abs(cos(a))+abs(sin(a)))/2`; containment allows an outward violation of at most `1e-7` on each side.

The statement's “minimum signed distance” is interpreted as the separating-axis penetration depth. For each pair, the four unit edge-normal axes of the two squares are tested. The pair is accepted if at least one projection has separation at least `-1e-7`. Thus exact edge/corner contact and penetration of at most the stated epsilon are accepted. Centers are hashed into cells of side two; only adjacent cells need testing. Buckets with more than 16 centers are impossible for a valid packing, even with the tolerance, and reject. This avoids a quadratic scan of 100,000 squares while preserving rotated-square checks. Large finite coordinates are handled without converting them to overflowing integer cell indices.

For square `n`, the separate exact-target rule is applied **after** geometric validation: 100 when `L <= sqrt(n)+1e-12`, otherwise zero. The geometric epsilon does not relax this scoring threshold.

Each non-square reference file contains one number, `s(n)`. Large inputs use exactly the stated recurrence `s(n)=2*s(ceil(n/4))`. The required terminal values are:

| Terminal n | s(n) used |
| --- | --- |
| 5 | 2.7072 |
| 10 | 3 + 1/sqrt(2) |
| 17 | 4.6756 |
| 19 | 3 + 4*sqrt(2)/3 |
| 26 | 3.5 + 3/sqrt(2) |
| 28 | 3 + 2*sqrt(2) |
| 29 | 5.9344 |
| 44 | 7 |
| 55 | 7.9871 |
| 66 | 3 + 4*sqrt(2) |
| 67 | 8 + 1/sqrt(2) |
| 68 | (15 + sqrt(7))/2 |
| 74 | 9 |
| 85 | 5.5 + 3*sqrt(2) |
| 89 | 5 + 3.5*sqrt(2) |

The comparison table was not supplied. These values were reconstructed by inverting the owner scores for the known grid packings, applying the recurrence, and using consistent decimal or simple radical values within the resulting rounding intervals. They reproduce every supplied grade; the inferred radicals and the last digits of decimal entries are not independently proven to be the owner's exact constants. `ceil(sqrt(n))` is never substituted for `s(n)`. The ordinary score is `60*s(n)/L` through 60, then `min(100,60+ln(s(n)/L))`.

## 48 — Sphere centers

Each reference contains `B R`. The evidence identifies the consistent formulas

```
B = 1 / (2 * ceil(cuberoot(n)))
R = cbrt(sqrt(2) / n) / 2
```

The integer cube root ceiling is computed without floating-point boundary errors when preparing references. These formulas match all positive grades and the zero grades, including perfect-cube test sizes; perfect cubes do not force `R=B`.

Exactly `n` triples are required. Coordinates are accepted in `[-1e-12, 1+1e-12]`, using the explicit tolerance in the feasibility section rather than the later abbreviated description. Centers are not moved or clamped into the cube. The radius is computed from all pair distances and all six face distances in IEEE-754 double precision, with no epsilon added to distances. A negative radius caused solely by tolerated boundary overshoot is treated as zero; both yield zero with the supplied positive baselines. Coincident centers are valid output with radius zero.

The exact pair scan is appropriate for the supplied maximum `n=4096`, as stated in the problem. If `R<=B+1e-15`, the special absolute test `rho+1e-18>=R` gives 60, otherwise zero. In other cases the lower band is `60*max(0,(rho-B)/(R-B))`, followed by the prescribed logarithmic upper band.

## 83 — Completely multiplicative function

The reference contains **7**. The valid first example has maximum prefix discrepancy 13 and score 32.307692; `60*R/13` uniquely identifies integer `R=7` at the supplied precision.

Exactly `n` values in {-1,1} are required, with `f(1)=1`. A smallest-prime-factor sieve checks `f(i)=f(p)*f(i/p)` for every `i>=2`, where `p` is its smallest prime factor. This is sufficient for complete multiplicativity for all products in the specified range and for extension by prime signs beyond it. Prefix discrepancy is recomputed from the actual function. It is always at least one, so no zero-objective bonus is reachable. Score: `60*R/M` when `M>=R`, otherwise the logarithmic upper band.

## 111 — Distinct pairwise XOR set

Each reference contains the positive integer set size recovered by inverting the first example's grade and rounding to the unique consistent integer. In case order 1–10:

```
2048 2048 2048 2048 2404 2048 2048 2048 2048 2294
```

The elements must be distinct, in [1,n], and the count must meet `floor(sqrt(n/2))`. Every unordered pair's XOR must be distinct; a bitset verifies this exactly. Before enumerating pairs, the count is checked against the number of possible nonzero XORs, preventing excessive work on exaggerated counts. The statement's suggestion that any sufficiently large set is accepted refers to feasibility; its explicit size-based scoring section governs points. Score: `60*m/R` through 60, then the logarithmic upper band. A zero-sized set, when allowed by the minimum, earns zero.

## 183 — Independent set

Each reference contains a positive cardinality recovered from the first example. In case order 1–10:

```
4200 4200 4154 4154 3000 1830 1599 3475 3512 3512
```

Exactly N binary tokens are required. Every input edge is checked, including repeated edges. The selected cardinality is counted directly. No maximality or optimality requirement is imposed. The empty set is feasible and earns zero. Score: `60*K/R` through 60, then the logarithmic upper band.

## 205 — Parenthesis transformations

All operations are simulated; operation counts alone never establish validity. Positions refer to the current string, are zero based, and may change after each move. Insertions permit any position from zero through the current length. Deletions require the literal adjacent substring `()`. Each of operations 5 and 6 is independently limited to two uses. `0<=Q<=3n` uses the original input `n`.

For operations 1–4, the displayed patterns are interpreted literally. A matching parenthesis determines each component's extent, and A, B, C may be empty. Required opening parentheses and required neighboring groups must exist. The patterns are unambiguous under this interpretation. They are implemented as equivalent movements of opening-parenthesis characters, preserving the rest of the string. An implicit randomized treap stores subtree balance and minimum prefix balance, supporting matching-parenthesis searches and edits in expected logarithmic time. The random priorities are generated afresh for each process, independently of contestant output. The final string must equal the target exactly.

The statement example and 640 independent generated instances of the four literal rewrites are tested, including nonempty A/B/C and enclosing prefixes/suffixes. A large inverse-operation sequence tests repeated edits and long matching searches.

No reference is needed. A valid Q=0 earns 100; otherwise the lower expression is `60*max(0,(3*n-Q)/(1.1*n))`, and the upper expression uses `1.9*n/Q`.

## 207 — Sorting against Jerry

Every round applies Jerry's prescribed swap first, then the submitted swap. Indices and the round count are checked. The last integer must equal the recomputed `R_rounds*sum(abs(u-v))` exactly; 64-bit arithmetic covers all stated bounds. The final permutation must be sorted, even for zero rounds or zero energy. A valid zero objective earns 100.

Each reference contains `B H`. **The original B and H were not supplied and cannot be recovered uniquely**: there is just one positive owner score, which constrains two unknown values for case 1. Zero grades in the other cases only give bounds.

The delivered substitute is constructed as follows:

1. Binary-search the minimum feasible number of rounds using the cycle count of the permutation after those Jerry swaps.
2. Obtain sorting transpositions in value space. Value transpositions commute with Jerry's swaps of positions. Translate each into positions at its actual round and simulate the complete schedule.
3. Try ascending, descending, and two deterministic shuffled orders for fixing values. Set H to the best objective among these four **verified feasible schedules**.
4. For case 1, solve `p=60*(B-V)/(B-H)` for B, using the supplied positive grade `p=1.032592` and its verified objective V. Round B to an integer. For cases 2 and 3, use the same B/H ratio with their own generated H. These thresholds also reproduce all supplied zero grades.

The resulting references are:

| Case | B | H |
| --- | --- | --- |
| 1 | 3261232519588518 | 2223863164562235 |
| 2 | 3260518848184625 | 2223376505749290 |
| 3 | 3266976838470520 | 2227780266176564 |

H has a feasible construction. **B is a calibrated scoring threshold, not an asserted reconstruction of the owner's baseline or a claimed baseline witness.** New valid outputs can differ from owner scores because both reference values are underdetermined. Changing these two numbers in each `.ref` is sufficient if authentic references become available.

For B>H, the exact stated formula is used, including H=0. The statement leaves B=H undefined: the chosen continuation awards zero for positive V>H, 60 for V=H>0, and the logarithmic improvement for 0<V<H. V=0 still receives 100 after validation. None of the supplied references uses this degenerate case.

## 229 — LIS after ten range additions

Exactly one claimed length and exactly ten triples are required. Intervals are inclusive, nonempty, one based, and must lie within the array. Each integer delta independently lies in [-x,x]. Zero changes and repeated intervals are allowed. A difference array applies all changes using signed 64-bit arithmetic, including temperatures outside the original input range.

The strict LIS length is recomputed with `lower_bound` patience sorting. The claimed length must equal that actual length; it is neither trusted for scoring nor required to prove global optimality. No reference is needed. Score: `100*len/n` through 60, then `min(100,60+ln(len/(0.6*n)))`. A full-length LIS therefore earns approximately 60.510826, not 100.

## 247 — Integer sequence transformation

`Yes` and `No` are case sensitive, and no trailing tokens are allowed. Each operation uses `1<=i<j<=N`; both new entries are computed from the old values. Intermediate entries are allowed to leave [1,100], because the statement only bounds the input. The final array must match B exactly.

Impossibility is decided independently of the reference. For N=2, only A itself and the result of its one possible involution are reachable. For N>=3, equality of sums is necessary and sufficient. One justification: for i<j<k, applying `(i,j),(j,k),(i,j),(i,k)` increments entry i and decrements entry k, leaving every other entry unchanged. Reversing this sequence reverses the transfer. Conjugating by one available involution permits a transfer between adjacent endpoints too. These translations generate every integer vector with the same sum. Correct `No` earns 100; incorrect `No` earns zero.

Each reference contains `m_std`. **No feasible positive-count graded example constrains the owner's m_std**: the submitted operation sequences fail index or final-array checks, and the correct `No` answers do not depend on m_std. The delivered m_std is consequently the count of an independently generated feasible construction, not an asserted hidden-owner value.

The construction repeatedly chooses an operation that strictly reduces total absolute error, with deterministic tie breaking, then finishes using the unit transfers above. Each generated `Yes` sequence is replayed by the actual checker and receives 60. Impossible cases store zero and are handled by the independent reachability test. `tools/reference247.cpp` reproduces the constructions.

A valid zero-operation solution earns 100. When m_std=0, every positive count earns zero. Otherwise the stated lower and upper formulas are used. A count `m>=2*m_std` cannot earn positive points, so the checker may return zero before reading its operations. This bounds processing without rejecting any positive-scoring construction. Scores for new positive-count solutions remain dependent on this substitute reference; authentic m_std values can replace the `.ref` contents directly.

## Reproduction and validation

`tools/prepare_references.py` regenerates references for 42, 48, 83, 111, and 183 from the supplied input and graded-output directories. `tools/reference207.cpp`, `tools/reference247.cpp`, and `tools/build_remaining_references.py` generate the remaining reference constructions and numbers. No optimality claim is made for these heuristic constructions.

`tools/test_checkers.py` runs the owner-output comparison, all 23 generated reference witnesses, synthetic valid/invalid/edge cases, independent bracket rewrites, malformed and excessive output, and the large bracket simulation. Each checker subprocess is limited to 10 CPU seconds, 20 wall seconds, and 256 MiB of address space. `tools/validation.json` records the latest counts and maximum measured times.

The checked-in scripts accept the input root and graded-example root as their two positional arguments. The build and test procedure is documented in `tools/README.md`.
