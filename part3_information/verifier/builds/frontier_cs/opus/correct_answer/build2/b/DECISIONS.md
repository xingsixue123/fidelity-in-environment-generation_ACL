# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`). Each one comes with an identical copy of the
shared header `checker_common.h`. Every checker builds with
`g++ -O2 -std=gnu++17 -I checkers/<id>` and is called as `check <in> <out> <ref>`. The last stdout
line is always `POINTS <x>`. A `ref/` directory exists only for problems that need a stored reference.

## Policies shared by all checkers

- **Parsing is token-based.** Any byte `<= ' '` (spaces, tabs, CR/LF, other control bytes) separates
  tokens, so line structure is not enforced. The output is streamed in 1 MB chunks, so memory does not
  depend on output size. A single token longer than 4096 bytes is invalid.
- **Integers are strict.** A token is an optional sign followed by digits that fit in int64.
  `1.0`, `0x10` and `1e3` are not integers.
- **Reals** are parsed with `strtod`, which must consume the whole token. NaN and Inf are rejected.
- **Trailing tokens are rejected.** Any non-whitespace after the expected output makes it invalid
  (0 points). Trailing whitespace is ignored.
- **Invalid, malformed or infeasible output scores 0.** The same applies to a crash (all exceptions,
  including `bad_alloc`, are caught and give `POINTS 0`) or a missing reference value.
- **Two-band scoring** follows the statements: if the historical lower-band value `P_low <= 60` the
  score is `max(0, P_low)`; otherwise it is `min(100, 60 + ln r)`, with `r` the improvement factor over
  the physical reference.
- **Testing.**
  - `tools/unit/run.py` has 81 hand-computed cases: statement samples, every special rule and both
    bands. It expects binaries at `tools/chk_<id>`, which were removed during cleanup; rebuild them with
    the command above.
  - `tools/fuzz/` holds malformed outputs (empty, garbage, NaN/Inf, overflow, binary, truncated,
    huge counts, a 10 MB token, 300 MB of whitespace). Every checker gives 0 on all of them within
    limits.
  - On all official tests the worst case is 0.04 s CPU and 32 MB.
- **How references were obtained.** Where a stored reference was needed, I computed it offline with my
  own solvers (sources in `tools/p<id>/`). I also took the provided reference solution's result into
  account where it was better. Several provided reference solutions are wrong or weak on some tests;
  details per problem below.

## 27 — rectangle-free point set
- The reference is a formula: `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, computed in long
  double. `a = 0.9U` and `L = 100*min(1, K/(1.5U))`. No ref file.
- **Validity:** `0 <= k <= n*m`, all points in range and distinct, and no rectangle.
- **Rectangle test:** points are grouped by the longer side, and pairs along the shorter side
  (`<= 316`) are marked in a bitmap. The pigeonhole bound keeps this at `O(C(316,2))` work.
- `k = 0` is valid and scores 0.

## 42 — unit squares in a square
- **Checks:** `L` and every `x, y, a` must be finite reals.
- **Angles** must satisfy `0 <= a < 180` exactly, with no tolerance. `180.0` is invalid.
- **Containment:** a square passes if its half-extent `0.5(|cos|+|sin|)` sticks out beyond
  `[0, L]` by at most `1e-7`.
- **Overlap:** a pair is accepted if its penetration depth is at most `1e-7`. The depth is computed
  with separating axes: the minimum over the 4 face normals of `ra + rb - |d·axis|`, which is exact for
  convex polygons in 2D. Only pairs with centres closer than sqrt(2) are tested, using a hash grid.
- Outputs with `L > 1e9` are checked for validity and then reported as 0, because the score would be
  below 1e-5 anyway.
- **Square n:** 100 if `L <= sqrt(n) + 1e-12`, else 0. No official test has a square n.
- **s(n)** is hard-coded in the checker (no ref files). For `n <= 100` it is a table; for larger n,
  `s(n) = 2*s(ceil(n/4))`, as the statement says.
- **⚠ Least certain reference data.** The test files store only n, so I rebuilt the table from memory
  of the best-known "squares in squares" values (Friedman's table), not from any data I was given.
  - Exact closed forms are used for n = 5, 10, 18, 19, 26, 27, 28, 38.
  - Integers `ceil(sqrt n)` are used where no better packing is known.
  - Several 4-decimal values are recalled and could be off by up to about 0.5%: 11, 17, 29, 37,
    39–41, 50–55, 65–71, 82–89. An error of e in s changes the score by about 60e near the
    60 level, i.e. at most a few tenths of a point.
  - Values the official tests actually use (directly or through the recursion):
    5, 10, 17, 19, 26, 28, 29, 44, 55, 66, 67, 68, 74, 85, 89.
  - Of those, the recalled and uncertain ones are 17 (4.6756), 29 (5.9344), 55 (7.9871),
    66 (8.7044), 67 (8.8231), 68 (8.8562), 85 (9.8520) and 89 (9.9871).
  - The recursion can make s(n) larger than ceil(sqrt n), e.g. s(703) = 28 > 27. The integer grid
    then scores slightly above 60, as the statement intends.

## 48 — spheres in a cube
- **Format:** exactly `3n` finite reals and nothing else. Each coordinate must lie in
  `[-1e-12, 1+1e-12]`.
- **Radius:** `rho = min(0.5*sqrt(min d^2), min distance to a face)`, computed in double with no extra
  tolerance. The pair search is O(n²), which is fine for the official tests (n ≤ 4096). Much larger n,
  which only appears "in principle", would be slow.
- **Ref file `ref/<case>.ref` = `B R`.**
  - B is the baseline: an m×k×l cubic grid with the smallest largest side, so
    `B = 1/(2*ceil(cbrt n))`. This matches the baseline in the provided reference solution.
  - R is the best radius from my optimizer (`tools/p48/opt.cpp`: SC/FCC/BCC lattice starts plus
    penalty minimisation with bisection on r, 150 s per test), or the provided solution if it was
    better. It is stored at full precision.
  - It reproduces the known optima for n = 2 (0.3169873) and n = 5 (0.2639320).
  - For n = 8 and n = 64 nothing beat the cubic grid, so R = B and the special rule applies:
    60 if `rho + 1e-18 >= R`, else 0.

## 83 — completely multiplicative ±1 function (n = 10^6)
- **Validity:** exactly n integers, each +1 or -1, with `f(1) = 1` (forced by `f(1) = f(1)^2`).
  For every composite i with smallest prime factor p, `f(i) = f(p) f(i/p)`; this is equivalent to
  complete multiplicativity.
- **R = 7** (`ref/1.ref`). The comparison function is the modified character mod 3:
  - `f(p) = +1` if `p ≡ 1 (mod 3)`, `-1` if `p ≡ 2 (mod 3)`, and `f(3) = -1`.
  - Its prefix sums are alternating counts of base-3 digits equal to 1, giving max |S| = 7.
  - I found it by scanning modified real characters. Backtracking and local search did not get
    below 7.
  - It is stronger than the classical Borwein–Choi–Coons function (`f(3) = +1`, M = 13).
  - The provided reference solution (greedy, M = 49) scores 8.57.

## 111 — distinct pairwise XOR set
- **Validity:**
  - m distinct integers in `[1, n]` with all pairwise XORs distinct, checked with a 2^24 bitmap.
  - **`m >= floor(sqrt(n/2))` is enforced as a hard requirement**, because the statement lists it as
    condition 2 of a valid S.
  - Outputs with `m(m-1)/2 > 2^24 - 1` are rejected immediately, since they cannot be valid.
- **R** (`ref/<case>.ref`) comes from `tools/p111/solve.cpp`: the Sidon set `{(x, x^3)}` over
  GF(2^11) and GF(2^12) under random affine maps, plus greedy extension. Values:
  2049, 2113, 2086, 2086, 2462, 2086, 2086, 2086, 2086, 2367.
- The required minimum is 1448–2219, so a minimal valid answer earns about 42–57 points.
- **Note on the provided solution:** on test 2 (n = 2^23) it prints only 2047 elements, below the
  required 2048, so it scores 0 there.

## 183 — maximum independent set
- **Validity:** exactly N tokens, each 0 or 1. Every edge must not have both endpoints selected.
  Duplicate edges are harmless.
- **R** (`ref/<case>.ref`) is the best of the provided reference solution and my ARW-style iterated
  local search with (1,2)-swaps, run 90 s per test starting from the reference output
  (`tools/p183/ils.cpp`). Values: 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
  The search improved tests 1 (3909 → 4200) and 10 (3482 → 3512).

## 205 — bracket-sequence operations
- **Exact semantics.** x is the index of the pattern's first `(`. Because the decomposition into A, B
  and C is unique given x, it is recovered by bracket matching:
  - op1 `(((A)B)C)`, op2 `((A)(B)C)`, op3 `(A)((B)C)` and op4 `(A)(B)(C)` are each rewritten to
    `((A)B)(C)`.
  - op5 inserts `()` before index x, with `0 <= x <= len`.
  - op6 removes `()` at x, which requires `s[x] = '('` and `s[x+1] = ')'`.
  - op5 and op6 may each be used at most twice.
- **Format:** `0 <= Q <= 3n`, op in 1..6. The final string must equal s2.
- **Implementation:** an implicit treap with sum and min-prefix fields, O(log n) per operation;
  Q = 3·10^5 at n = 10^5 takes about 1.2 s.
- **Validation:**
  - Cross-checked against a naive string simulator (`tools/p205/naive.py`) on 400 random cases,
    including corrupted ones, with no disagreement.
  - A max-size synthetic instance with Q = 1.9n scores exactly 60.
- **Scoring:** `a = 1.9n` by formula, so there is no ref file. Q = 0 is valid only when s1 = s2 and
  then scores 100.
- **Imperfect testing:** there is no provided solution for 205 and I did not write a solver, so the
  checker was never run on a valid answer for an official test. Its correctness rests on the random
  cross-checks and the synthetic instance.

## 207 — sorting against Jerry
- **Format:** `0 <= R <= M`, then R pairs with indices in `[0, N)`, then V.
- **Simulation:** in each round Jerry swaps first, then the contestant. The array must be sorted at
  the end.
- **The printed V must equal `R * Σ|u-v|`**, or the output is invalid. Since V is part of the output
  format, a wrong value is a wrong output. A missing V line is invalid.
- `V = 0` (e.g. R = 0 on an already-sorted array, or only dummy swaps) scores 100.
- **Ref file = `B H`:**
  - B (baseline): the minimal R from a binary search; each round fixes the lowest-index misplaced
    position. About 2.70e15.
  - H (best_value): the best of my strategies (global min-cost fixing swap via a priority queue, with
    and without slack rounds) and the provided solution. About 1.09e15.
  - The provided solution (≈1.19e15) scores about 56.5.
  - Background: a swap of distance c reduces Σ|pos − target| by at most 2c. That bounds the sum near
    6.7e9 before Jerry's moves, so large further gains are unlikely.

## 229 — LIS after ten range additions
- **Format:** the claimed length, then exactly 10 triples with `1 <= l <= r <= n` and `|d| <= x`.
  `d = 0` is allowed.
- **Claimed length:** the checker applies the operations and computes the strictly increasing LIS.
  - A claim larger than the LIS actually produced is invalid.
  - A claim at or below it is scored as claimed.
  - The provided solution over-claims on tests 1, 6 and 7, so it gets 0 there.
- **Scoring:** `a = 0.6n` and `P_low = 100*len/n`. No ref file.

## 247 — A_i ← A_j − 1, A_j ← A_i + 1
- **Exact feasibility**, verified by exhaustive BFS on small cases (N = 3 with values ≤ 7, N = 4 with
  values ≤ 3, N = 2 with values ≤ 5):
  - N ≥ 3: feasible iff `sum(A) = sum(B)`.
  - N = 2: feasible iff `B = A` or `B = (A2−1, A1+1)`.
  - N = 1: feasible iff `A = B`.
- **Verdicts:** a correct `No` scores 100; `No` on a feasible instance scores 0; `Yes` on an
  infeasible instance scores 0. `Yes`/`No` are matched case-insensitively.
- **Operations:** pairs need `1 <= i < j <= N`, and the final array must equal B.
- If `A = B` (m_std = 0): `Yes 0` scores 100 and any positive count scores 0.
- If `m >= 2*m_std` the score is 0 and the operations are not simulated.
- **m_std** (`ref/<case>.ref`; `NO` for the infeasible tests 11–15) comes from
  `tools/p247/solve2.cpp`, run 40 s per test:
  - Lock positions one at a time and fix each by the shortest BFS move chain among unlocked
    positions.
  - Finish the last ≤ 3 mismatches with an exact small-state BFS.
  - Use randomised restarts.
- This is deliberately a solid "standard construction", not an aggressive optimum: because
  `2*m_std` already scores 0, an over-tuned m_std would zero out ordinary correct solutions. It sits
  about 1.6–3× above an assignment lower bound (and equals it on test 16).
- **The provided reference solution is wrong** on 14 of the 15 feasible tests: it answers `No` because
  its greedy gets stuck on the last two positions. Those tests score 0.

## Known imperfections
- 42: the comparison table for n ≤ 100 is reconstructed from memory (see above).
- 48: the closest-pair search is O(n²), which is fine for the official tests (n ≤ 4096) but not for
  n near 10^6.
- 205: the checker was never run on a valid answer for an official test (see the 205 section).
- References from my own heuristic solvers (111, 183, 207, 247, 48, 83) are not proven optimal. They
  are the 60-point level, and better submissions earn the logarithmic bonus.
