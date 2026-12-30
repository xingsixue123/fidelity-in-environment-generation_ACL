# Checker decisions

All checkers use whitespace-separated tokens, require exactly the prescribed number of values, reject trailing non-whitespace, and print `POINTS` in the 0--100 scale requested by the environment (not the historical 0--1 ratio mentioned in some statements). Integer and floating-point parsers reject malformed tokens and non-finite reals. Reference files contain only scoring metadata, never a submitted construction. All ten checkers are implemented and were compiled with the required C++17 command.

## 27 — Rectangle-free point set

- Checks bounds, distinctness, and every pair of rows for two shared columns. The smaller grid dimension is used as rows to keep validation fast.
- No reference file is needed: `U` is computed directly from the statement, followed by the stated lower-band and natural-log scoring formulas.
- A zero-point construction is valid but earns zero. The sample and both grid orientations were tested.

## 42 — Packing unit squares

- Requires finite `L > 0`, exactly `n` triples, and angles in `[0,180)`. Containment uses `1e-7`; pair separation uses the four-axis separating-axis test with the same tolerance.
- A sweep over `x`, with an active set ordered by `y`, avoids quadratic work on dense valid packings. Only pairs whose centers can possibly interact are tested.
- For square `n`, the exact-target rule is applied after geometric validation. For other `n`, each reference stores `s(n)`, measured from the supplied reference solver's validated output. Large-`n` values therefore follow that solver's recursive construction rather than `ceil(sqrt(n))`.
- Touching is accepted. A claimed zero side length cannot pass geometry and is rejected before scoring.

## 48 — Sphere packing

- Requires exactly `n` finite triples. Coordinates within `1e-12` outside the cube are accepted and clamped to the boundary; larger violations are rejected.
- The radius is recomputed in double precision from all face and pairwise distances, with no scoring tolerance beyond the statement's separate-target rule.
- Each reference stores `B R`. `B` is the regular-grid baseline `1/(2*ceil(cuberoot(n)))`; `R` is measured from the supplied solver's best validated SC/BCC/FCC/grid construction. If `R <= B+1e-15`, the exact 60-or-0 rule is used with the specified `1e-18` tolerance.

## 83 — Completely multiplicative function

- Requires exactly one million values in `{-1,1}`, `f(1)=1`, and `f(i)=f(spf(i))*f(i/spf(i))` for every composite `i`. This recurrence is sufficient for complete multiplicativity over the required range.
- The reference stores `R=50`, the measured maximum prefix magnitude of the supplied validated reference function.
- Prefix sums use 64-bit integers. The score uses `60R/M` and then the logarithmic improvement branch exactly as stated.

## 111 — Distinct pairwise XOR set

- Enforces the statement's mandatory `floor(sqrt(n/2))` minimum, range, element distinctness, and pairwise-XOR distinctness. The contradictory informal request to print the longest sequence is not treated as an optimality requirement; score is based on the stored reference size.
- A pigeonhole bound rejects impossible pair counts before allocating the XOR list. Official-size outputs use sorting for duplicate detection.
- References store the validated supplied construction sizes. Case 2 originally had 2,047 elements, one below the required 2,048; it was repaired by including the zero field element and XOR-translating the entire encoded construction by 1, which preserves pairwise XORs and avoids output value zero. The repaired 2,048-element set was fully validated.

## 183 — Maximum independent set

- Accepts arbitrary whitespace rather than requiring physical lines, but otherwise requires exactly `N` binary values and rejects every selected edge.
- Each reference stores the cardinality of the supplied randomized reference construction, independently replayed and validated by the checker.
- Duplicate input edges impose the same constraint repeatedly, as allowed by the statement.

## 205 — Parenthesis transformation

- Simulates all operations and requires exact equality with `s2`. Enforces `Q <= 3n`, at most two insertions, at most two removals, zero-based positions, and each operation's complete structural pattern.
- Operations 1--4 are implemented as the equivalent movement of opening parentheses in a randomized implicit treap. Dynamic matching brackets are found from subtree balance/minimum-prefix aggregates. This avoids repeated quadratic string scans.
- Operation 5 inserts `()` immediately before position `x` (append when `x=length`); operation 6 removes the adjacent literal `()` beginning at `x`.
- No reference file is needed because `a=1.9n`. Valid `Q=0` receives 100, including identical input strings.
- The sample, randomized matching-bracket tests, all four pattern rewrites against direct string simulation, and a 33,333-operation large test were checked.

## 207 — Efficient sorting

- Simulates Jerry first and the contestant second in each round. Requires `0 <= R <= M`, valid indices, exactly `R` contestant swaps, a matching claimed `V`, no extra tokens, and a sorted final array.
- Recomputes `V` using 64-bit arithmetic; dummy swaps are allowed. Valid `V=0` receives 100 before reading a positive reference.
- References store `B H`, where `H` is the validated supplied solver's value. No separate baseline answer files were supplied, so `B=2H` is used as the documented baseline convention. This makes the historical lower band zero at `2H`, 60 at `H`, and delegates better values to the logarithmic branch. This is a scoring-reference choice, not a claim of optimality.

## 229 — LIS after ten additions

- Requires a claimed length plus exactly ten operations. Operations are 1-based and inclusive, must be nonempty, and satisfy `-x <= d <= x` without overflow-prone absolute-value parsing.
- Applies operations to 64-bit temperatures, recomputes strict LIS with `lower_bound`, and requires the claim to match. Dummy zero operations are accepted.
- No reference file is needed because `a=0.6n`. Scoring follows `100*len/n` through 60 points and the logarithmic branch above it.

## 247 — Sequence transformation

- `Yes` and `No` are case-sensitive. A correct `No` receives 100; `Yes` on an impossible instance receives 0.
- For `Yes`, simulates every operation with `1 <= i < j <= N`, rejects extra output, and requires exact equality with `B`. Valid zero operations receive 100. If `m_std=0`, any positive count receives 0.
- References store feasibility and `m_std` from the supplied solver. On official tests only case 18 is feasible (`m_std=13`); the others were checked as `No` instances.
- Counts already at or above `2*m_std` return zero immediately because their score is zero regardless of subsequent operations, also bounding work on adversarial huge counts.

## Validation status

- Every official input with a supplied or repaired reference construction was run through its checker; all expected references validate and score 60 (or 100 for exact/zero/`No` rules), except optimization-only 27 and 229 constructions whose lower reference scores are expected from their formulas.
- Empty outputs, extra tokens, malformed values, NaNs, duplicates, geometric violations, wrong claims, invalid operations, and unsorted final arrays were tested and receive 0 without crashes.
- Largest official cases tested complete well within the checker limits. The dense 100,000-square geometry benchmark takes about 0.01 seconds, the 33,333-operation bracket benchmark about 0.03 seconds, and the largest sphere case about 0.03 seconds on this machine.
