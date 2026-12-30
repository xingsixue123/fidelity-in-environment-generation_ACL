# Checker decisions

All checkers are C++17 programs. They use whitespace-delimited tokens, require exactly the output items specified by the statement, reject extra non-whitespace tokens, reject malformed/non-finite numeric input, and always finish with `POINTS x`. Unless stated otherwise, integer counts must agree exactly with the number of supplied items. Reference files contain decimal values, one per supplied test.

## 27 — rectangle-free grids
- Coordinates are one-based, unique, and in range. A newly inserted cell is checked against every pair consisting of an earlier cell in its row and an earlier cell in its column; this is exactly the rectangle condition.
- The owner examples establish that the scoring implementation uses the integer bound `U=floor(min(...))`, rather than the un-floored expression. The checker uses that integer bound, including in the `0.9*U` reference.
- No reference file is needed.

## 42 — square packing
- All `n` triples are required. Angles use degrees and must satisfy `0 <= a < 180`; `L` must be positive. Containment uses the rotated square's exact four-corner extent and absolute tolerance `1e-7`.
- Pairwise validity uses the separating-axis test for the four face normals, also with absolute tolerance `1e-7`. A spatial hash avoids quadratic work on the large tests. Zero grid coordinates are canonicalized so `-0` and `0` cannot evade a pair check.
- Perfect-square `n` uses only the exact-target rule and does not need a reference value. For the supplied non-square tests, `ref/<case>.ref` stores `s(n)`, recovered from the stated formula and the owner's per-case score. This avoids assuming an undetermined general comparison table.
- Scoring uses `60*s/L` below the branch point and `60+ln(s/L)` above it, capped at 100.

## 48 — sphere packing
- Exactly `n` triples are required. Coordinates up to `1e-12` outside the cube are accepted and clamped to the cube before distances are computed; all other outside coordinates are rejected.
- Radius is the minimum face distance and half the minimum pairwise Euclidean distance, without a scoring tolerance. The official quadratic computation is used.
- The reference radii are `B=0.5/ceil(cbrt(n))` and `R=0.5*2^(1/6)/cbrt(n)`. These formulas reproduce every nonzero owner score and the zero baseline scores.
- The separate `R<=B+1e-15` rule uses the stated absolute tolerances. As a defensive limit outside the official tests (`n<=4096`), inputs with `n>10000` are rejected rather than risking an excessive quadratic run.

## 83 — completely multiplicative function
- Exactly `n` values in `{-1,1}` are required and `f(1)=1`. A least-prime-factor sieve checks `f(i)=f(p)*f(i/p)` for every `i`; this inductively checks complete multiplicativity.
- The maximum absolute prefix sum uses integer arithmetic. The stored comparison for the sole test is `R=7`, giving the owner's `60*7/13` score.

## 111 — distinct pairwise XOR set
- The declared size, element count, uniqueness, range, minimum required size, and pairwise-XOR uniqueness are enforced. A hash set of previous XOR values detects collisions immediately.
- Reference sizes are stored per test. They are 2048 except case 5 (2404) and case 10 (2294), as determined by the exact-match and one-element-improvement owner scores.
- A set smaller than `floor(sqrt(n/2))` is infeasible even if the scoring formula would otherwise give partial credit.

## 183 — maximum independent set
- Exactly `N` binary values are required. Every input edge, including duplicate edges, is checked against the selected mask.
- Stored references are `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512` for cases 1 through 10. Case 1 consequently gives `60*3938/4200`; all other valid example outputs match their reference.

## 205 — parenthesis transformation
- `Q` must be in `[0,3n]`; operations 5 and 6 are each limited to two uses. Positions are zero-based. Insertion at the current end is allowed; deletion requires `()` at the supplied position.
- Operations 1–4 are parsed as the precise three-component patterns in the statement, with empty components allowed. An implicit treap stores the current bracket string and supports balanced-component matching, local movement, insertion, and deletion without quadratic string copying.
- The final string must equal `s2` exactly. `Q=0` receives 100 only after that equality check. The sample and 500 randomized sequences covering all four regular operations were tested against an independent string simulator.

## 207 — efficiency sorting
- `R` must be in `[0,M]`. Jerry's swap is applied before each contestant swap. Indices are checked, the actual distance sum and `V=R*sum(distance)` are recomputed, the claimed `V` must match, and the final permutation must be sorted.
- Arithmetic for `V` uses a 128-bit intermediate. A valid zero-efficiency result receives 100.
- **Imperfect reference reconstruction:** the original answer files containing `B` and `H` were not supplied, and only case 1 has a positive owner score, so the two values are not uniquely identifiable. Case 1 uses `H=1` and solves for `B` from the owner score. Cases 2 and 3 put `B` at the valid example's value (and `H=B/2`), reproducing their zero scores. Thus all graded examples agree, but scores for substantially better alternative outputs may differ from the owner's unavailable targets.

## 229 — ten range additions
- Exactly one claimed LIS length and ten `(l,r,d)` triples are required. Bounds and `-x<=d<=x` are enforced, including `d=0` operations.
- A difference array applies all operations in 64-bit arithmetic. A strict lower-bound LIS is computed in `O(n log n)`, and the claimed length must equal the computed length.
- Scoring uses `0.6*n` as the upper-band reference; no reference file is needed.

## 247 — sequence operations
- `Yes`/`No` is case-sensitive and no extra tokens are accepted. `No` receives 100 only for an impossible instance and needs no reference file.
- Sum invariance is used for impossibility. For `N>=3`, equal-sum instances are treated as reachable; for `N=2`, the checker explicitly accepts only the initial state or its single operation image.
- Every operation is simulated with the required simultaneous update, indices must satisfy `1<=i<j<=N`, and the final array must equal `B`. Zero operations receive 100 only after final equality; if `m_std=0`, positive operation counts receive zero.
- **Imperfect reference reconstruction:** for possible supplied tests, `m_std` is the declared count from the owner's ex2 construction attempt. Those particular outputs are invalid, so these counts are plausible standard-construction references rather than independently validated minima. They do not affect any supplied nonzero example (all such examples are invalid or are correct `No` answers), but positive `Yes` scores are less certain than in the other checkers.
