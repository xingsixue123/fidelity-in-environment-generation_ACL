# Checker Design Decisions

All 10 checkers are implemented in self-contained C++17 (`checkers/<id>/check.cpp`, compiling cleanly with `g++ -O2 -std=gnu++17 -I checkers/<id>`).

## Common Choices Across All Checkers

- **Output contract & exit status**: Every checker prints a single line `POINTS <x>` to `stdout` (`POINTS 0` for `<= 0` or invalid, `POINTS 100` for `>= 100`, and `POINTS %.12f` in between) and exits with status `0`, never crashing or hanging on malformed/adversarial outputs.
- **Parsing strictness**:
  - Whitespace-delimited token parsing (standard ASCII whitespace: space, `\t`, `\r`, `\n`, `\v`, `\f`), tolerating arbitrary spaces/blank lines and CRLF line endings while rejecting any trailing non-whitespace tokens after the expected output (`expect_eof()`).
  - Binary NUL (`\0`) bytes are not treated as whitespace and cause immediate rejection.
  - Strict integer parsing (`read_int64` / `read_uint128`): optional leading `+` or `-` (only `+` for unsigned), followed by 1+ ASCII digits with exact range/overflow checking; rejects decimals (`1.0`), hex (`0x10`), non-digits, and overflows.
  - Strict floating-point parsing (`read_double`): matches `^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$` parsed via `strtod` and checked with `std::isfinite`; rejects `NaN`, `Inf`, `-Inf`, hex floats (`0x1p0`), and trailing junk.
  - **Adversarial resource guards**: Each buffered `FastReader` caps total bytes read from a contestant file at 128 MB and caps single token length (4096 bytes for standard tokens, 64 bytes for integers) to stay well within the 10 s CPU / 20 s wall / 256 MB RAM checker limits even on multi-GB or single-token adversarial outputs.
- **Score reporting**: Although several statements inherit phrasing like "reports P/100" from their original platform, per the environment contract every checker outputs `POINTS <x>` with `x` in `[0, 100]` (clamped and NaN-guarded).

---

## Problem 27 (No Axis-Parallel Rectangle on Grid)

- **Reference value**: Closed-form from the statement; no `.ref` files are needed.
  - `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`. To prevent IEEE-754 rounding errors when `n` or `m` is a perfect square (e.g., `100 100`, `10 10000`), perfect-square roots are computed exactly in integer arithmetic and non-square roots in `long double`.
- **Feasibility & complexity**:
  - Accepts `0 <= k <= n*m`, distinct pairs `(r, c)` in `[1, n] x [1, m]` in any order.
  - Transposes internally when `n > m` so `R = min(n, m) <= sqrt(n*m) <= 316`. Iterates over columns marking unordered row pairs `(r1, r2)` in an `R x R` boolean table; by pigeonhole, either a duplicate pair (rectangle) is detected immediately or total pair checks are at most `R*(R-1)/2 <= 49,770`, guaranteeing `O(n*m)` worst-case runtime even on adversarial full-grid outputs.
- **Edge cases**: `k = 0` is accepted as valid and earns `0` points (consistent with the statement's rule that zero maximization objective is not a full-score exception).

---

## Problem 42 (Packing Unit Squares in a Square)

- **Reference values (`checkers/42/ref/<case>.ref`)**:
  - The 20 official tests are all non-square `n` whose `ceil(n/4)` chains terminate in 15 base values `n <= 100`: `{5, 10, 17, 19, 26, 28, 29, 44, 55, 66, 67, 68, 74, 85, 89}`.
  - For each base `n`, we ran structured geometric templates (4-corner axis-aligned + rotated block, diagonal strips, pinwheel) combined with smooth-abs FIRE continuous relaxation, accepting only packings strictly verified to tolerance `1e-11` (10,000x tighter than the checker's `1e-7`).
  - Resulting verified base `s(n)` values:
    - `s(5) = 2.707106781187` (`2 + 1/sqrt(2)`, optimal)
    - `s(10) = 3.707106781187` (`3 + 1/sqrt(2)`, optimal)
    - `s(17) = 4.677675788351`
    - `s(19) = 4.886776953867`
    - `s(26) = 5.621320343560` (`3.5 + 1.5*sqrt(2)`)
    - `s(28) = 5.828427124746` (`3 + 2*sqrt(2)`)
    - `s(29) = 6.000000000000` (integer grid; note `29` has known tighter packings ~`5.93`, so this reference is slightly looser than the theoretical best-known record)
    - `s(44) = 7.000000000000` (integer grid)
    - `s(55) = 8.000000000000` (integer grid)
    - `s(66) = 8.707106781187` (`8 + 1/sqrt(2)`)
    - `s(67) = 8.707106781187` (`8 + 1/sqrt(2)`)
    - `s(68) = 8.828427124746` (`6 + 2*sqrt(2)`)
    - `s(74) = 9.000000000000` (integer grid)
    - `s(85) = 9.778193895028`
    - `s(89) = 10.000000000000` (integer grid)
  - For `n > 100`, `s(n)` is computed strictly via the statement's recurrence `s(n) = 2 * s(ceil(n/4))` (never replaced by `ceil(sqrt(n))`), and stored in `checkers/42/ref/<case>.ref`. The checker also embeds the same fallback table if an empty ref file is passed.
  - **Imperfection note**: For `n in {29, 44, 55, 74, 89}`, our solver did not find a valid packing strictly smaller than `ceil(sqrt(n))`, so their base `s(n)` equals `ceil(sqrt(n))`. Every stored `s(n)` is backed by an actual verified valid packing.
- **Geometric checks & tolerances**:
  - **Angles**: Strict `0 <= a_i < 180` (floating-point `-0.0` satisfies `>= 0.0` and is accepted; `180.0` or `< 0` is rejected).
  - **Containment (`eps = 1e-7`)**: Axis-aligned half-extent is `h = 0.5 * (|cos(theta)| + |sin(theta)|)`; requires `x - h >= -1e-7`, `x + h <= L + 1e-7`, `y - h >= -1e-7`, `y + h <= L + 1e-7` (per-coordinate `L_inf` outward violation).
  - **Non-overlap (`eps = 1e-7`)**: Uses exact Separating Axis Theorem (SAT) over the 4 edge normals of the two unit squares. For overlapping convex polygons, `-max_sep` over the edge normals equals the exact Euclidean penetration depth (distance from the origin to the boundary of the Minkowski difference); rejected iff `max_sep < -1e-7`.
  - **Complexity**: Uses a 2D sweep-line sorted by `x` with an active `std::set` ordered by `y` (window `REACH = 1.42 > sqrt(2) + 1e-7`). Since active squares are mutually non-overlapping, at most `O(1)` squares fall within any `1.42 x 2.84` window, guaranteeing `O(n log n)` worst-case runtime for all finite `L` (even adversarial `L = 1e300` or all squares stacked on one point).
- **Perfect square `n`**: Detected via exact integer square check; applies the statement's exact-target rule `100` if `L <= sqrt(n) + 1e-12`, else `0`.

---

## Problem 48 (Sphere Packing in a Unit Cube)

- **Reference values (`checkers/48/ref/<case>.ref`)**: Each file stores `B R`.
  - Baseline `B = 1 / (2 * ceil(n^(1/3)))` (simple cubic grid).
  - Comparison radius `R` is obtained from an actual verified valid packing for each of the 15 test cases (`n = 2..4096`):
    - Exact analytical optimal packings for `n = 2` (`0.316987298107781`), `n = 5` (`0.263932022500210`), `n = 8` (`0.25`, matching `B`), and `n = 13` (`0.207106781186547`).
    - Multi-lattice search (SC, BCC, standard FCC, square-layer rotated FCC, FCC `[111]`, HCP with origin-shift optimization) combined with FIRE continuous repulsion relaxation for `n <= 400`, beating `B` strictly on every test except `n = 8` (where `R == B = 0.25` is optimal and exercises the statement's `R <= B + 1e-15` branch).
- **Feasibility & precision**:
  - Checks exactly `3n` finite doubles, each within `[-1e-12, 1 + 1e-12]`.
  - Computes `face_r = min_i min(x, 1-x, y, 1-y, z, 1-z)` and exact IEEE-754 double minimum squared pairwise distance via `x`-sorted pruning (`dx*dx >= min_d2` break, producing the bit-for-bit identical result to `O(n^2)` while staying fast even for large `n`), then `rho = max(0, min(0.5 * sqrt(min_d2), face_r))`.
  - Note: If a coordinate lies in `[-1e-12, 0)` or `(1, 1 + 1e-12]`, it passes coordinate feasibility, yields `face_r < 0`, clamps `rho = 0`, and scores `0` points.
  - Implements the exact `R <= B + 1e-15` branch (`60` if `rho + 1e-18 >= R`, else `0`).

---

## Problem 83 (Completely Multiplicative Function)

- **Reference value (`checkers/83/ref/1.ref`)**: `R = 5`.
  - Obtained by starting from the non-principal Dirichlet character mod 3 (`f(3) = -1`, which gives `M = 7`) and running exact dyadic-block minimum-deviation DP over primes in `(L, 2L]`, yielding a fully verified completely multiplicative function on `1..1,000,000` with `M = 5` (65 prime deviations from `chi_3`).
- **Feasibility**:
  - Reads exactly `n` integers, each in `{-1, 1}`.
  - Enforces `f(1) == 1` (since `f(1*1) = f(1)^2 = 1`).
  - Uses an `O(n)` linear sieve to compute smallest prime factor `spf[i]` and verifies `f(i) == f(spf[i]) * f(i / spf[i])` for all composite `i <= n`, which is necessary and sufficient for `f(xy) = f(x)f(y)` across all `xy <= n`.

---

## Problem 111 (Distinct Pairwise XOR Set)

- **Reference values (`checkers/111/ref/<case>.ref`)**:
  - For each of the 10 tests (`n` from `4,194,304` to `9,847,922`), constructed and strictly verified a large XOR-distinct set using APN cubic maps `(x, x^3)` in `GF(2^11)` (`+ 2^22`) and `GF(2^12)` under randomized invertible `GF(2)` linear bit-maps and XOR shifts, followed by greedy extension (`R` ranges from `2049` to `2492`, all well above `floor(sqrt(n/2))`).
- **Feasibility choices**:
  - **Enforcing `|S| >= floor(sqrt(n / 2))`**: The statement explicitly lists `2) |S| >= floor(sqrt(n / 2))` as a required condition in the Description (and reiterates it in Notes), and Scoring states "All feasibility and interaction limits apply before scoring; invalid output receives zero." Accordingly, the checker strictly enforces `m >= isqrt(n / 2)` (computed in exact integer arithmetic, mathematically identical to `floor(sqrt(n / 2))`) and scores `0` if violated.
  - **Adversarial pigeonhole guard**: Since all elements lie in `[1, n]`, all pairwise XORs lie in `[1, 2^bits - 1]`. If `m*(m-1)/2 > 2^bits - 1`, the checker rejects immediately in `O(1)` time without allocating or reading an adversarial list.
  - Element distinctness and pairwise XOR distinctness are checked using compact bitsets (~3.25 MB total at `n = 10^7`).

---

## Problem 183 (Maximum Independent Set)

- **Reference values (`checkers/183/ref/<case>.ref`)**:
  - Computed with a C++ dynamic minimum-degree greedy + 1-2 swap local search + ARW-style Iterated Local Search solver (12 s per test case in parallel), strictly verified against every edge (`R` = 2437, 975, 1292, 957, 3000, 1830, 1599, 976, 1038, 1342 for tests `1..10`).
- **Feasibility**:
  - Reads `N` values strictly in `{0, 1}` with no extra tokens, then streams all `M` edges from `<input file>` checking `!(chosen[u] && chosen[v])` (naturally handles multiple edges and self-loops if any).
  - `K = 0` is valid and earns `0` points.

---

## Problem 205 (Sequence Transformation)

- **Reference value**: Closed-form `a = 1.9 * n`; no `.ref` files needed.
- **Simulation & exactness**:
  - Uses an augmented implicit Treap (storing `+1` for `'('`, `-1` for `')'`, subtree `sz`, `sum`, and `min_pref`) to find matching closing parentheses `match(pos)` and execute every operation 1–6 in `O(log n)` time (~0.2 s for max-scale `n = 100,000, Q = 300,000`!).
  - Operations 1–4 reduce cleanly to 1 or 2 single-character moves of `'('` after verifying exact structural preconditions, and were differentially verified against a literal string-matching implementation over 80 random multi-step sequences and 320 invalid-operation cases.
  - Strictly enforces `0 <= Q <= 3n`, `op in {1..6}`, at most 2 uses of Op 5, at most 2 uses of Op 6, valid 0-indexed positions in the current string length, and final string equality with `s2`.
  - `Q = 0` earns `100` points only after verifying `s1 == s2`.

---

## Problem 207 (Efficient Sorting)

- **Reference values (`checkers/207/ref/<case>.ref`)**: Each file stores `B H` (`baseline` and `best_value`).
  - For all 3 tests (`N = 200,000, M = 600,000`), binary search finds the exact minimum feasible rounds `minR` (`199983`, `199986`, `199991`).
  - **Baseline `B`**: Standard IOI 2015 Sorting algorithm at `minR` decomposing cycles in index order (`V ≈ 2.22e15 .. 2.24e15`).
  - **Target `H` (`best_value`)**: Cycle edge-contraction min-heap solver prioritizing swaps `(u, P[u])` that minimize `d + wasted_phi` (`V ≈ 1.005e15 .. 1.008e15`, ~2.2x better than baseline), strictly verified end-to-end.
- **Feasibility & precision**:
  - Enforces `0 <= R <= M`, all swap indices `0 <= u_k, v_k < N`, final array sorted (`S[i] == i`), and **exact equality** between the contestant's printed `V` on the final line and `R * sum |u_k - v_k|` computed in 128-bit unsigned integer arithmetic (`unsigned __int128`).
  - Scoring arithmetic uses `long double` (80-bit extended precision on x86_64) to avoid precision loss on ~`10^16` efficiency values.
  - Valid solutions with `V = 0` (after verifying sorting and `claimed_V == 0`) receive `100` points unconditionally.

---

## Problem 229 (Farmer John LIS After 10 Range Additions)

- **Reference value**: Closed-form `a = 0.6 * n`; no `.ref` files needed.
- **Feasibility choices**:
  - Enforces exact token structure: 1 integer `claimed_len`, followed by exactly 10 triples `(l, r, d)` with `1 <= l <= r <= n` and `-x <= d <= x`, and no trailing tokens.
  - Applies range additions using 64-bit `int64_t` difference array (avoiding 32-bit overflow since `t_i <= 10^9` and 10 additions of `±10^9` span `[-10^10, 1.1e10]`).
  - Computes the exact **strictly increasing** LIS length (`std::lower_bound`) in `O(n log n)` and requires `claimed_len == actual_len` (rejecting both over-claimed and miscomputed lengths).

---

## Problem 247 (Sequence Operation Transformation)

- **Reference values (`checkers/247/ref/<case>.ref`)**:
  - Exact mathematical feasibility is proven and checked directly from input `A, B`:
    - `N = 1`: feasible iff `A_1 == B_1`.
    - `N = 2`: feasible iff `(A_1, A_2) == (B_1, B_2)` or `(A_2 - 1, A_1 + 1) == (B_1, B_2)`.
    - `N >= 3`: feasible iff `sum(A) == sum(B)` (proven via 4-op `±1` gadgets and involution symmetry).
  - Tests `11..15` have `sum(A) != sum(B)` (`No`, stored as `-1` in `.ref`); the remaining 15 tests are feasible (`Yes`).
  - For feasible tests, `m_std` was computed via a bidirectional (forward `A -> B` and reversed `B -> A`) randomized multi-restart solver combining direct multiset-alignment moves, `2k`-op sweeps, 2-op pivot swaps, 4-op 3-cycles, and 3-op transpositions, with every solution strictly verified (`m_std` ranges from `12` on `N=8` to `943` on test `20`).
- **Feasibility & parsing choices**:
  - Note: Several official test inputs contain `A_i` up to `110` despite the statement's `1 <= A_i, B_i <= 100`; the checker trusts input values as `int64_t` and imposes no bounds on intermediate `A_i` values during simulation.
  - Verdict string is case-sensitive exact `"Yes"` or `"No"` as specified in the statement. `"No"` must have no trailing tokens and earns `100` iff infeasible, `0` iff feasible.
  - For `"Yes"`, enforces `M >= 0`, `1 <= i_k < j_k <= N`, streaming simulation in `O(1)` extra memory, and `A == B` after all `M` operations. To prevent timeouts on adversarial huge `M` (e.g. `10^9`), any `M > 5,000,000` with `m_std == 0 || M >= 2 * m_std` is immediately scored `0` (as `P_low = 0` regardless of validity).
  - Handles `m_std = 0` per the statement (`M = 0` earns `100`, `M > 0` earns `0`).
