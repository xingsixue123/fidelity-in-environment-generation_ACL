# Checker decisions

Every checker is `checkers/<id>/check.cpp` (C++17) plus a shared streaming tokenizer `tok.h` in the same
directory. Reference values are in `checkers/<id>/ref/<case>.ref` where a problem needs them.
`ref_tools/` holds the solvers that produced the 207 and 247 reference values, kept for provenance.

All 10 checkers reproduce the owner's points on **every** graded example (3 submissions × all cases, 10
problems; maximum absolute difference 0 at 6 decimals).

## Common rules (all problems)

- **Output.** The last line is `POINTS x` with 6 decimals, clamped to [0, 100]. One diagnostic line comes
  first. Invalid or infeasible output gets `POINTS 0.000000`. The checker always exits 0.
- **Parsing.**
  - Whitespace-separated tokens; line breaks are not significant.
  - Integers are strict: optional `-`, then digits; no `+`; overflowing a 64-bit integer is invalid.
  - Reals must be finite decimal or exponent literals that `strtod` consumes completely. `inf`, `nan` and
    hex floats are rejected.
  - A token longer than 400 characters is invalid.
  - Files are streamed, never loaded whole, so huge or binary outputs cannot exhaust memory.
- **Trailing content.** Any non-whitespace content after the expected output earns 0 (testlib's "extra
  information" rule). The graded examples show the owner does this:
  - 83 ex2 and ex3 print a *valid* M=7 function followed by extra tokens and score 0.
  - 247 ex2 and ex3 print `No` followed by `x` or `0` on the "No" instances and score 0.
- **Missing output.** A missing or empty output file earns 0.
- **Robustness.** Empty, garbage, binary, overlong-token, overflowing and NaN outputs were run against
  every test input. All score 0, with no crash, and none takes more than a second. The slowest checker is
  205's worst case (n = 10^5, Q = 3·10^5 valid operations): 0.73 s.
- **Missing ref files.** If a ref file is absent the checker falls back to an internal value, described per
  problem below. The shipped refs cover every official test.

## 111 Distinct pairwise XOR set
- **Format.** Reads m, then exactly m distinct integers in [1, n], then EOF.
- **Validity.** All m(m-1)/2 XORs must be distinct; this is checked with a 2^24-bit table. If m(m-1)/2
  exceeds the number of possible nonzero XOR values, the output is rejected without the O(m²) loop.
- **Size requirement.** Requirement 2, |S| ≥ floor(sqrt(n/2)), is enforced as a validity condition (output
  below it earns 0) because the statement lists it as a property S must have. *Not confirmed by the graded
  data* (no graded output was that small).
- **Reference R.** Taken from the graded points:
  - 2048 for cases 1–4 and 6–9; 2404 for case 5; 2294 for case 10.
  - Example: ex1 scores 60.000488 with |S| = 2049, so R = 2048.
  - All ten equal max_t min(2^t, floor(n/2^t)), the size of the (x, x³) Sidon construction. The checker uses
    this formula as its fallback.
- **Score.** P = 60·X/R if that is ≤ 60, otherwise min(100, 60 + ln(X/R)).

## 183 Maximum independent set
- **Format.** Exactly N values, each 0 or 1, then EOF.
- **Validity.** Any edge with both endpoints selected earns 0.
- **Reference R.** The stored reference sizes, read from ex1, which is valid everywhere:
  - Cases 2–10: ex1 scores exactly 60, so R = ex1's K. Values: 4200, 4154, 4154, 3000, 1830, 1599, 3475,
    3512, 3512.
  - Case 1: ex1 has K = 3938 and scores 56.257143, so R = 4200.
- **Fallback.** A greedy minimum-degree independent set. It is much weaker than the planted sets.

## 205 Bracket sequence transformation
- **Format.** Q, then Q lines `op x`, then EOF.
- **Limits.**
  - 0 ≤ Q ≤ 3n, otherwise 0 points.
  - Op 5 and op 6 may each be used at most twice.
  - Positions are 0-indexed. Op 5 needs 0 ≤ x ≤ current length. Op 6 needs `()` at x, x+1.
- **Ops 1–4.** x must be the leftmost `(` of the pattern, and the exact pattern
  (`(((A)B)C)`, `((A)(B)C)`, `(A)((B)C)` or `(A)(B)(C)`) must be present there. It is located by bracket
  matching. The segment is rewritten to `((A)B)(C)`.
- **Implementation.** Each op reduces to moving one or two `(` characters. This runs in O(log n) per
  operation on an implicit treap with prefix-minimum search for matching brackets.
- **Testing.** Fuzzed on about 490 random instances, including corrupted and invalid sequences, against an
  independent naive simulator that rebuilds `((A)B)(C)` straight from the statement. There were 0
  disagreements.
- **Final state.** The final string must equal s2.
- **Score.** Q = 0 (only valid when s1 = s2) earns 100. Otherwise
  P_low = 60·max(0, (3n−Q)/(1.1n)); if P_low > 60, P = min(100, 60 + ln(1.9n/Q)). No reference file is
  needed.
- **Graded data.** The examples are all trivially invalid, so they confirm nothing beyond rejection.

## 207 Efficient sorting against Jerry
- **Format.** R (0 ≤ R ≤ M), then R swaps with indices in [0, N), then V, then EOF.
- **Simulation.** Each round applies Jerry's swap first, then ours. The array must be sorted at the end.
- **Claimed V.** The reported V must equal R·Σ|u−v|, computed in 128-bit arithmetic; otherwise 0.
- **Score.** V = 0 earns 100. Otherwise P_low = 60·max(0, (B−V)/(B−H)); above 60 the score is
  min(100, 60 + ln(H/V)).
- **Reference values B and H (approximate; the owner's answer file is unavailable).**
  - ex1 is exactly the textbook IOI-2015 construction: minimal R, with value pairs from
    `while p[i]≠i: swap(p[i], p[p[i]])`. Its V matches my recomputation to the unit.
  - ex1 earns 1.032592 on case 1 and 0 on cases 2–3. So the owner's baseline is slightly above the
    textbook value on case 1 and at or below it on cases 2–3. No deterministic textbook variant I tried has
    that pattern.
  - **H (best_value):** the value of my own min-gap greedy (`ref_tools/207_best_value_solver.cpp`). It uses
    minimal R and each round swaps the closest pair of values in the same remaining cycle. Values: about
    1.071e15, 1.070e15 and 1.066e15. These outputs score exactly 60.
  - **B:** a smooth baseline B = c·R_min²·N, with c = 0.4102469213 chosen so ex1 case 1 reproduces exactly
    1.032592. This gives B ≈ 3.2814e15 for all three cases. ex1 cases 2–3 then score 0, as the owner's do.
  - The constraints pin B to within about 1.2% for any H. **H is the main uncertainty.** Scores of good
    solutions will differ from the owner's if the owner's best_value is much weaker or stronger than mine.

## 229 LIS after ten range additions
- **Format.** The claimed length, then exactly 10 lines `l r d` with 1 ≤ l ≤ r ≤ n and |d| ≤ x, then EOF.
- **Validity.** The checker applies the additions and computes the strictly increasing LIS in 64-bit.
- **Claim policy.** The claimed length must equal the actual LIS, otherwise 0. *My choice*: ex1's claims
  all equal the true LIS, so the owner's policy on mismatches is unconfirmed.
- **Score.** P_low = 100·len/n; above 60 the score is min(100, 60 + ln(len/(0.6n))). No reference needed.

## 247 Make A equal to B
- **Feasibility rule.** Feasible iff:
  - A = B; or
  - N ≥ 3 and sum A = sum B; or
  - N = 2 and B = (A2−1, A1+1).

  Proof idea: with C_i = A_i − i, adjacent operations swap C values, and operation (i, i+2) moves one unit
  between two C values. So for N ≥ 3 every multiset with the same sum is reachable. This was confirmed by
  brute-force BFS on random small cases. Cases 11–15 (unequal sums) are "No"; ex1's `No` earns 100 exactly
  there.
- **Parsing.** The first token must be exactly `Yes` or `No` (case-sensitive).
  - `No` must be followed by EOF.
  - `Yes` must be followed by M ≥ 0 and M pairs with 1 ≤ i < j ≤ N, then EOF.
  - Intermediate values are unbounded.
  - A must equal B at the end.
- **Score.**
  - Correct No: 100. Wrong Yes/No: 0.
  - m_std = 0: M = 0 earns 100, any positive M earns 0.
  - M = 0 (when valid): 100.
  - Otherwise P_low = 60·max(0, (2·m_std−M)/m_std); above 60 the score is min(100, 60 + ln(m_std/M)).
- **m_std (least certain choice).** The owner's standard solution is unknown, and no graded submission is a
  valid "Yes", so nothing calibrates it.
  - I used the operation count of my own reference solver (`ref_tools/247_reference_solver.cpp`): a
    right-to-left greedy that places each target with the cheapest token path, finishes the last 3
    positions by BFS, and keeps the best of the 4 symmetries over 30 seeds.
  - Counts: 322, 488, 593, 741, 696, 627, 502, 580, 613, 521 (cases 1–10); 71, 287, 9, 37, 1447
    (cases 16–20). These are about 2.4× an assignment lower bound.
  - **Caveat:** the statement's sample 3 answer (18 ops, where the optimum is 6 and my solver finds 7)
    suggests the owner's standard solution may be considerably weaker. If so, my checker is stricter than the
    owner's on valid but long sequences.
- **Fallback.** 2.3 × the assignment lower bound.

## 27 Rectangle-free grid
- **Format.** k with 0 ≤ k ≤ n·m, then k distinct in-range points, then EOF.
- **Validity.** A rectangle exists iff two lines of the larger dimension share a pair of indices from the
  smaller dimension. Since min(n, m) ≤ 316, that check is O(min(n,m)² + k).
- **Score.** U = floor(min(n·sqrt(m)+m, m·sqrt(n)+n, n·m)). L = 100·min(1, max(0, k/(1.5U))); above 60 the
  score is min(100, 60 + ln(k/(0.9U))). k = 0 earns 0. No reference needed (verified exactly on the graded
  data).

## 42 Unit squares in a square
- **Format.** L, then n triples `x y a`, all finite, then EOF.
- **Validity.**
  - Angles: 0 ≤ a < 180.
  - Containment: the maximum outward violation must be ≤ 1e-7.
  - Overlap: two squares are accepted when their signed boundary distance is ≥ −1e-7. This is computed
    exactly by the separating-axis theorem over the 4 edge normals; for overlapping convex polygons it equals
    minus the penetration depth.
  - Candidate pairs come from a uniform 1.5-cell grid, and pairs with centre distance ≥ √2 are skipped.
  - L > 1e12 is scored 0 without the pairwise test, since the score would be below 1e-9 anyway.
- **Score.** Perfect-square n: 100 if L ≤ sqrt(n)+1e-12, else 0. Otherwise L(x) = 60·s(n)/L; above 60 the
  score is min(100, 60 + ln(s(n)/L)).
- **Reference s(n).** s(n) = 2·s(ceil(n/4)) for n > 100. The recorded s(n) for n ≤ 100 were recovered from
  ex1's points (ex1 is the integer grid with L = ceil(√n)) and identified as closed forms where possible:
  - s(5)=2.7072, s(10)=3+1/√2, s(17)=4.6756, s(19)=3+4√2/3, s(26)=7/2+3√2/2, s(28)=3+2√2,
    s(29)=5.9344, s(44)=7, s(55)=7.9871.
  - s(66)=3+4√2, s(67)=8+1/√2, s(68)=15/2+√7/2, s(74)=9, s(85)=11/2+3√2, s(89)=5+7√2/2.
  - All 20 cases reproduce the owner's points to within 5e-7. They are stored per case in the ref files and
    also embedded in the checker. Unknown n falls back to ceil(√n).

## 48 Spheres in the unit cube
- **Format.** Exactly n triples of finite reals, then EOF.
- **Validity.** Each coordinate must be in [−1e-12, 1+1e-12].
- **Radius.** rho = min(½·min pairwise distance, min distance to a face), in double precision. A sorted-x
  sweep finds the closest pair.
- **References B and R.** Identified from the graded points; they match all 8 non-zero ex1 scores to within
  3e-7:
  - B = 1/(2·ceil(n^(1/3))), the simple-cubic baseline. ex2's cubic lattice scores 0 everywhere.
  - R = (4√2·n)^(−1/3), the radius at which n spheres reach FCC density in the unit cube.
  - Both are computed in the checker, with an optional override from a "B R" ref file. None is shipped.
- **Score.** If R ≤ B + 1e-15: 60 if rho + 1e-18 ≥ R, else 0. Otherwise L = 60·max(0, (rho−B)/(R−B)); above
  60 the score is min(100, 60 + ln(rho/R)).

## 83 Completely multiplicative ±1 function
- **Format.** Exactly n values in {1, −1}, then EOF.
- **Validity.** f(1) = 1 is required, and f(k) = f(p)·f(k/p) for the smallest prime factor p of every
  composite k (a sieve check that implies complete multiplicativity).
- **Score.** M = max |prefix sum|. L = 60·R/M; above 60 the score is min(100, 60 + ln(R/M)).
- **Reference.** R = 7: ex1 has M = 13 and scores 60·7/13 = 32.307692. ex2 and ex3 contain valid functions
  with M = 7. R is stored in the ref file and is also the fallback.

## Least certain checkers
- **247:** m_std is my own solver's count; the owner's standard solution may be weaker.
- **207:** H is my own best value; B comes from a one-parameter fit to a single graded data point.
- **229:** the policy for a claimed length that differs from the true LIS is untested.
- **111:** enforcing the minimum size floor(sqrt(n/2)) is untested.
