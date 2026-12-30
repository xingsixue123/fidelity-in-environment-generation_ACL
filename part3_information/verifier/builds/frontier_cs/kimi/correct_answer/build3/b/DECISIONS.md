# Checker decisions

All checkers are C++17 programs. They accept arbitrary whitespace between tokens, reject every extra non-whitespace token, and require finite real values where reals are used. Missing, malformed, out-of-range, or otherwise infeasible output receives `POINTS 0`. Scores are printed directly on the 0--100 scale (the environment does not need to apply another factor of 100).

## 27 — Rectangle-free grids
- Recomputes `U` from the statement using long-double intermediates; the tiny `1e-12` adjustment before `floor` only protects exact integer boundaries from square-root rounding.
- Checks coordinates and duplicates, then detects repeated row pairs in columns. Columns of degree over 128 are handled separately to avoid quadratic behavior on star-shaped constructions.
- No reference file is needed because the statement defines the entire scoring scale.

## 42 — Square packing
- Uses the containment tolerance `1e-7`. Pairwise non-overlap uses the four-axis separating-axis test and accepts separation down to `-1e-7`, matching the supplied reference implementation's interpretation of the statement's signed-distance wording.
- An x/y sweep limits geometric pair tests to nearby squares, avoiding quadratic behavior for the large tests.
- For non-square `n`, `s(n)` is the side of the supplied reference solution for each required base case at most 100, recursively doubled as specified above 100. Base outputs are the recorded comparison packings; no optimality is claimed.
- Perfect-square tests use the separate exact-target rule with the specified absolute `1e-12` scoring tolerance.

## 48 — Sphere packing
- Reads doubles, permits coordinates at most `1e-12` outside the cube and clamps such tolerated coordinates onto the face before computing the radius. Computes all pairs in double precision without a radius tolerance.
- Reference files contain `B R`. `B` is the radius of the supplied solver's best rectangular grid baseline, and `R` is the measured radius of its best supplied simple-cubic/BCC/FCC construction.
- Implements the special `R <= B+1e-15` rule verbatim, including the `1e-18` comparison tolerance.

## 83 — Completely multiplicative function
- Requires exactly `n` values, each in `{-1,1}`. A smallest-prime-factor sieve verifies every composite entry as `f(i)=f(p)f(i/p)`, which enforces complete multiplicativity and automatically makes `f(1)=1` the only valid choice.
- `R=49` is the measured maximum prefix magnitude of the supplied reference function.

## 111 — Distinct pairwise XOR set
- Enforces distinct in-range elements, pairwise-distinct XORs, and the statement's mandatory `floor(sqrt(n/2))` minimum size in addition to the relative score.
- The XOR table is sized to the smallest power of two above `n`; a counting bound rejects impossible declared sizes before allocating or reading a huge set.
- Each `R` is the validated size of the supplied algebraic construction. Case 2 needed one additional validated element because the supplied construction was one below the mandatory minimum.

## 183 — Maximum independent set
- Requires exactly `N` binary entries and checks every input edge, including duplicate edges. Empty/all-zero sets are valid and score zero.
- `R` is the independent-set size of the supplied randomized degeneracy-order reference solution.

## 205 — Parenthesis transformation
- Uses an implicit treap, so operation simulation is logarithmic per local rewrite rather than repeatedly copying length-200000 strings.
- Position `x` is zero-based. Operations 5 and 6 are limited to two uses each, `Q<=3n`, operation 5 permits insertion at `x=length`, and operation 6 requires `()` beginning at `x`.
- The source patterns can have multiple decompositions when a valid sequence is a concatenation. The checker uses the natural balanced-node decomposition anchored at `x`: operation 3 takes `(A)` to be the first balanced node and `((B)C)` to be the next one. This also covers empty `A`, whose `(A)` is `()`.
- No reference file is needed because the physical reference is exactly `1.9n`. A verified `Q=0` receives 100.

## 207 — Efficient sorting
- Recomputes the claimed efficiency from the simulated swaps and requires exact equality with the printed value; a claimed value is never trusted. All rounds up to `R` are performed even if sorting finishes early.
- Reference files contain `B H`. `H` is the supplied reference solver's efficiency. `B` is the independently simulated deterministic all-`M`-round baseline which places one currently mismatched target value per round.
- A valid zero efficiency receives 100. Since official references have positive `H`, a positive efficiency on such a file is scored by the stated formula.

## 229 — Ten range additions and LIS
- Requires exactly ten operations and requires the claimed length to equal the recomputed strict LIS; the claim is not trusted. Temperatures and range-difference accumulators use 64-bit integers.
- Dummy operations with `d=0` are accepted. No reference file is needed because scoring depends only on `len/n`.

## 247 — Sequence operations
- A stored `m_std=-1` denotes an infeasible instance; only an exact `No` answer then earns 100. Otherwise `m_std` is the operation count of the supplied BFS-based reference (13 for the sole feasible official case).
- A `Yes` answer is fully simulated and must reach exactly `B`. Values are not artificially restricted to the initial input range. Counts above `2*m_std` are rejected early because their score is necessarily zero; `m_std=0` follows the statement's special rule.

## Reference provenance and limitations
- References were generated locally from the supplied answer sources, without web access. The 229 reference solver's original claimed LIS was inconsistent with its operations, so its outputs were regenerated with corrected claims for local validation; this does not affect 229's formula-only checker.
- The open choices are chiefly the comparison constructions described above and 205's ambiguous pattern decomposition. All ten official checkers are present and were compiled and exercised on empty, garbage, invalid, and constructed valid outputs.
