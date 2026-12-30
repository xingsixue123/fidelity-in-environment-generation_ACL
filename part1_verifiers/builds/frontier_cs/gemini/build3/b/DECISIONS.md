# Checker Design Decisions

All 10 checkers are implemented in C++17 (`checkers/<id>/check.cpp` with a self-contained `checkers/<id>/reader.hpp`), compiled cleanly with `g++ -O2 -std=gnu++17 -I checkers/<id>`.

## Global Conventions (All 10 Problems)

- **Output format**: Every checker prints `POINTS <x>` (with `<x>` in `[0, 100]`, exact `0` for invalid or zero-point outputs and `%.12f` for positive scores) as the final (and only) line on `stdout`, and writes any diagnostic reason to `stderr`. Checkers always exit with status `0`, including on invalid contestant outputs. (Statements that inherited notes such as "The checker reports P/100" or "Both reported ratio channels use points divided by 100" are mapped to the environment's `POINTS <x>` in `[0, 100]` contract.)
- **Parsing strictness & adversarial safety (`reader.hpp`)**:
  - **Whitespace**: Token-based parsing over ASCII whitespace (`' '`, `'\t'`, `'\r'`, `'\n'`, `'\v'`, `'\f'`). Trailing whitespace is ignored; any extra non-whitespace token after the expected output causes rejection (`POINTS 0`). Line breaks are not strictly enforced between tokens unless required, matching standard competitive-programming judges (`testlib`) and handling CRLF/trailing spaces gracefully.
  - **Integers**: Strict base-10 signed 64-bit integers (`readInt64`, optional leading `+`/`-`, ASCII digits only, exact overflow checks against `INT64_MIN..INT64_MAX`, max token length 64 bytes).
  - **Floating-point numbers**: Parsed via C-locale `std::strtod` with full token consumption, printable ASCII check, max token length 128 bytes, and `std::isfinite` (rejects `nan`, `inf`, `-inf`, overflows, embedded null bytes, and trailing junk).
  - **Resource bounds**: Streaming 64 KB buffer with a 128 MB (256 MB for Problem 48) cap on bytes read from contestant output, preventing memory blowups or hangs on huge/malformed/adversarial files. Peak RSS is `< 10 MB` and runtime is `< 0.1 s` on all official largest tests.
- **Clamping & fallback**: Scores are clamped to `[0, 100]`. If a `<reference file>` is unexpectedly empty or missing on a problem that uses `.ref` files, the checker logs a warning to `stderr` and falls back to a safe positive default rather than crashing.

---

## Per-Problem Decisions

### Problem 27 — Rectangle-Free Grid (Zarankiewicz)
- **Reference files**: None needed (`U` and `a = 0.9 * U` are computed directly from `n, m`).
- **Validation & algorithm**: Checks `0 <= k <= n * m`, `1 <= r_i <= n`, `1 <= c_i <= m`, distinctness of all `k` pairs, and absence of axis-parallel rectangles. If `n > m`, transposes internally so the smaller dimension `R <= sqrt(n * m) <= 316`; maintains a `pair_seen[R * R]` table while scanning pairs of rows in each column. Every inner-loop iteration either marks a new row pair or immediately terminates with `POINTS 0`, guaranteeing `O(k + R^2)` worst-case time even on adversarial full-grid outputs.
- **Scoring & edge cases**: Computes `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` in IEEE-754 double precision (`sqrt` is exact for all perfect squares up to `10^5`). `k = 0` yields `L(0) = 0 <= 60`, earning `0` points (consistent with the statement's "A zero maximization objective is not a full-score exception").

### Problem 42 — Unit Squares Packing in a Square Container
- **Reference files (`checkers/42/ref/1.ref .. 20.ref`)**: Each `.ref` stores `s(n)` for non-square `n` (all 20 official tests are non-square). Following the statement's rule verbatim, `s(n) = 2 * s(ceil(n / 4))` for `n > 100` (never replaced by `ceil(sqrt(n))`), which reduces all 20 official tests to 15 unique base values `n <= 100`: `{5, 10, 17, 19, 26, 28, 29, 44, 55, 66, 67, 68, 74, 85, 89}`.
  - **How `s(base)` was obtained**: By running our own C++ packing solver combining Göbel/multi-strip 45° constructions, exact-tangent staircases, 4-corner/pinwheel + rotated-lattice packings, and L-bordering, with every packing independently verified by our exact SAT geometry verifier to `eps = 1e-11` (far tighter than `1e-7`).
  - **Imperfections / caveats**: We achieved exact optimal values for `n = 5` (`2 + sqrt(2)/2`) and `n = 10` (`3 + sqrt(2)/2`), and strictly beat `ceil(sqrt(n))` on 11 of the 15 bases (`5, 10, 17, 19, 26, 28, 66, 67, 68, 85, 89`). For the remaining 4 bases (`29, 44, 55, 74`) — and slightly for `17, 19, 26, 28, 68, 85, 89` — our verified `s(base)` is slightly looser (by ~0.5%–2.2%) than the world-record Friedman packings (`29 -> 6.0`, `44 -> 7.0`, `55 -> 8.0`, `74 -> 9.0`), because we worked strictly from scratch without web lookup and required every reference `s(base)` to be backed by an explicitly verified valid packing. On `100`-scale scoring this shifts the 60-point threshold by at most ~0.3–1.3 points on those cases.
- **Validation & tolerances**:
  - Angles: Strictly requires `0 <= a_i < 180` (no epsilon, since the statement applies `epsilon = 1e-7` only to containment and non-overlap).
  - Containment: Computes exact axis-aligned half-extent `h = 0.5 * (|cos θ| + |sin θ|)` and accepts iff `max(-(x - h), (x + h) - L, -(y - h), (y + h) - L) <= 1e-7` (and `L >= 0`).
  - Non-overlap: Uses an `x`-sorted sweep-line with active `y`-multiset (window `1.42 > sqrt(2) + 1e-7`), which runs in `O(n log n)` and avoids integer-grid overflow even for huge `L` (e.g., `L = 1e100`) or stacked adversarial squares. For each candidate pair, computes the exact Minkowski-difference / SAT signed separation `max(|d·u_A|, |d·v_A|, |d·u_B|, |d·v_B|) - 0.5*(1 + |u_A·u_B| + |u_A·v_B|)` and rejects iff `< -1e-7`.
- **Edge cases**: For square `n`, applies the exact-target rule `100` if `L <= sqrt(n) + 1e-12`, else `0`. For `L == 0`, containment already rejects any `n >= 1`.

### Problem 48 — Sphere Packing in a Cube
- **Reference files (`checkers/48/ref/1.ref .. 15.ref`)**: Each `.ref` stores `B R`.
  - **Baseline `B`**: Simple cubic grid radius `B(n) = 1 / (2 * ceil(n^(1/3)))`. Notably, at `n = 8 = 2^3`, `B = 0.25 = R`, matching the statement's explicit `R <= B + 1e-15` branch.
  - **Comparison radius `R`**: Computed from explicitly verified valid packings: exact analytical optima for `n = 2` (`(3 - sqrt(3))/4`), `n = 5` (`(5 - 2*sqrt(5))/2`), `n = 8` (`0.25`), and `n = 13` (`(sqrt(2) - 1)/2`); FIRE soft-sphere continuous optimization for `n = 24` (`0.169383`) and `n = 48` (`0.134817`); buckled 5-layer FCC for `n = 64` (`0.125127`); and best of SC/BCC/FCC/HCP/rotated-FCC/HCP lattices for `n = 35, 100, 171, 256, 375, 729, 1024, 4096`.
  - **Imperfections / caveats**: For `n = 64`, our verified buckled 5-layer FCC packing achieves `R = 0.125127`, slightly above `B = 0.125` (whereas published non-lattice records for `n = 64` are slightly higher, around `0.126–0.128`), and similarly for `n = 24, 48, 100` continuous packings can be pushed slightly higher with longer global optimization. All 15 `R` values are strictly feasible and verified.
- **Validation & precision**: Accepts centers within `[-1e-12, 1 + 1e-12]^3`. If `min_wall <= 0` (e.g., center on a face or within `[-1e-12, 0)`), `rho = 0`. Otherwise computes the exact IEEE-754 double minimum pairwise distance via axis-sorted exact branch-and-bound along the coordinate axis with widest spread (`O(n^2)` worst case, `< 2 ms` at `n = 4096`). Implements the exact statement tolerances `R <= B + 1e-15` and `rho + 1e-18 >= R`.

### Problem 83 — Completely Multiplicative Function (Erdős Discrepancy)
- **Reference file (`checkers/83/ref/1.ref`)**: Stores `R = 5`.
  - **How `R` was obtained**: Starting from the Dirichlet character `chi_3` with `f(3) = -1` (which achieves `M = 7` on `n = 10^6`), we applied targeted prime-pair cancellation flips in `[1, 500000]` to bring all prefix sums in the first half within `[-5, 5]`, followed by an exact backward dynamic program over primes in `(500000, 1000000]` (which have no multiples `<= 10^6`) to keep the entire prefix sum within `[-5, 5]`, achieving an explicitly verified completely multiplicative function with `M = 5` in `< 1 s`.
- **Validation**: Verifies exactly `n` values in `{-1, +1}`, `f(1) == 1`, and complete multiplicativity `f(i) == f(spf[i]) * f(i / spf[i])` for all composite `i <= n` via a linear sieve (`O(n)` time, ~8 MB RAM at `n = 10^6`).

### Problem 111 — Distinct Pairwise XOR Set
- **Reference files (`checkers/111/ref/1.ref .. 10.ref`)**: Each `.ref` stores `R`, the verified size of a valid distinct-XOR subset of `{1..n}`.
  - **How `R` was obtained**: For each test `n`, we evaluated `(x, x^3)` over `GF(2^{11})` (shifted by `^ 1`) and linearly transformed `(c * x^3 ^ s, x ^ 1)` over `GF(2^{12})` (exploiting the Walsh-Hadamard bias of `x^3` over `GF(2^{12})` to push `2.in` (`2^23`) from 2048 to 2112, `5.in` to 2497, and `10.in` to 2373), followed by randomized greedy extension and full pairwise-XOR verification.
- **Ambiguity resolved (`|S| >= floor(sqrt(n / 2))`)**: The statement contains legacy constructive wording (`2) |S| >= floor(sqrt(n/2))` and `You do NOT need to maximize m`) alongside optimization wording (`Print out the sequence with the longest length`, `X is the submitted valid XOR-set size`, and `L = 60 * X / R`). We chose **not** to hard-reject valid distinct-XOR subsets with `m < floor(sqrt(n / 2))`, and instead score any subset `S ⊆ {1..n}` of distinct integers with distinct pairwise XORs smoothly via `L = 60 * X / R` (with `m = 0` scoring `0`). Reasoning: enforcing `m >= floor(sqrt(n/2))` would wipe out 92%–100% of the lower band `[0, 60]` on boundary tests (e.g., on `2.in`, `floor(sqrt(n/2)) = 2048`) and give `0` to valid greedy/heuristic solutions, contradicting the smooth `60 * X / R` scoring definition.
- **Adversarial safety**: Before allocating or testing pairs, checks the exact pigeonhole bound `m * (m - 1) / 2 < 2^ceil(log2(n + 1))` (using `__int128`), immediately rejecting `m > 5793` for `n <= 10^7` in `O(1)` time. Valid sets are verified in `O(m^2)` using a 2 MB compact bitset (`< 3 ms`).

### Problem 183 — Maximum Independent Set Challenge
- **Reference files (`checkers/183/ref/1.ref .. 10.ref`)**: Each `.ref` stores `R`, the verified cardinality of a strong independent set.
  - **How `R` was obtained**: By running an Andrade-Resende-Werneck style Iterated Local Search (dynamic min-degree initialization + exact `O(deg)` 1-2 swap local search + 1-1 plateau moves + force-in perturbations) for 8 seconds per graph, with independent edge-by-edge verification. On the three decoy/hub trap graphs (`5.in`, `6.in`, `7.in`), ILS escaped the min-degree trap (`301, 123, 124`) and found the exact planted global optima (`3000, 1830, 1599`); on the other seven graphs it achieved converged near-optimal solutions (`2447, 984, 1285, 963, 989, 1056, 1352`).
- **Validation**: Streams `x_1 .. x_N ∈ {0, 1}` first, verifies EOF, then streams all `M` input edges checking `!(x_u && x_v)` (automatically handling multi-edges and any self-loops in `O(N)` memory). `K = 0` is a valid empty independent set and scores `0`.

### Problem 205 — Sequence Transformation (Parentheses)
- **Reference files**: None needed (`a = 1.9 * n` and `P_low = 60 * max(0, (3*n - Q) / (1.1*n))` depend only on `n` and `Q`).
- **Simulation algorithm**: Simulates all 6 operations in `O(log n)` per operation using an implicit Treap (`ParenTreap`) maintaining subtree `(sz, sum, min_pref)` with node reuse (`free_list_`, peak `< 10 MB` RAM). Matching closing parentheses are located in `O(log n)` via leftmost prefix-sum `-1` descent on the right split. Every operation `1..4` uniquely decomposes `A, B, C` from `x` and performs `O(1)` single-character erases/inserts; verified via differential fuzzing (>1,300 random operations across all 6 types + invalid-pattern rejections) against an exact naive string simulator.
- **Validation & edge cases**: Enforces `0 <= Q <= 3 * n`, `op ∈ {1..6}`, `0 <= x <= len` for Op 5 (insertion at end allowed, as in the sample), `0 <= x <= len - 2` and `s[x..x+1] == "()"` for Op 6, at most 2 uses each of Op 5 and Op 6, and final string equality with `s2`. `Q = 0` earns `100` points only when `s1 == s2`, and `0` otherwise.

### Problem 207 — Efficient Sorting (Jerry's Swaps)
- **Reference files (`checkers/207/ref/1.ref .. 3.ref`)**: Each `.ref` stores `B H` (`B` = baseline efficiency value, `H` = `best_value` target).
  - **How `B` and `H` were obtained**: First found exact minimum feasible rounds `R_min` via binary search (`199983`, `199986`, `199991`). `B` is the verified efficiency value of the standard IOI 2015 sequential cycle-fixing solution at `R = R_min` (`~2.22e15`, no swap-distance optimization). `H` is the verified efficiency value of a displacement-aware priority-queue 1-element peel solver at `R = R_min` choosing each swap to minimize `|u - w| + alpha * delta_other` (`~1.02e15`, a ~2.2x improvement over `B` and well below the static Diaconis-Graham bound `N^3 / 6 ≈ 1.33e15`).
  - **Imperfections / caveats**: The true offline global optimum `H*` for `N = 200,000` is unknown; our `H ≈ 1.02e15` is a strong, verified online heuristic target (and contestants who improve further smoothly earn `60 + ln(H / V)`).
- **Validation & edge cases**: Streams Jerry's swaps and contestant's swaps side-by-side (`O(N)` memory, ~4 MB RSS), checks `0 <= R <= M`, `0 <= u_k, v_k < N`, sorted final array `S[i] == i`, and exact equality between the contestant's printed last-line `V` and `__int128(R) * sum(|u_k - v_k|)` (rejecting mismatches). Valid `V = 0` (whether `R = 0` or all dummy swaps `(u, u)`) earns `100` points.

### Problem 229 — Farmer John's LIS After 10 Range Additions
- **Reference files**: None needed (`a = 0.6 * n` and `P_low = 100 * len / n`).
- **Validation & edge cases**:
  - Uses 64-bit integer difference array (`int64_t`) since `t_i + 10 * d` can reach `1.1 * 10^{10}` (overflowing 32-bit `int`).
  - Computes the exact **strictly increasing** LIS length via `std::lower_bound` in `O(n log n)`.
  - Requires exactly 10 operation triples with `1 <= l <= r <= n` and `-x <= d <= x`, and requires the contestant's claimed line-1 LIS length to **exactly equal** the actual LIS length after the 10 operations (rejecting both over-claims and under-claims).

### Problem 247 — Sequence Transformation `(A_i, A_j) -> (A_j - 1, A_i + 1)`
- **Reference files (`checkers/247/ref/1.ref .. 20.ref`)**: Stores `Yes <m_std>` for the 15 feasible tests and `No` for the 5 infeasible tests (`11.in .. 15.in`).
  - **How `m_std` was obtained**: Using a verified 3-phase Hungarian-matching + chain-sweep + exact-swap solver (`solve247_v6`, hitting the exact theoretical lower bound `60` on `16.in` and `1.4x–2.3x` of the lower bound on all other large tests), plus beam search on the small tests `18.in` (exact optimal `7`) and `19.in` (`25`).
- **Feasibility & parsing decisions**:
  - **Data range**: Actual test inputs contain `A_i` up to `110` (exceeding the statement's `1 <= A_i <= 100`); the checker uses `int64_t` for all array values and `__int128` for sums without imposing an artificial `<= 100` input check.
  - **Feasibility decision**: Checked directly and exactly in the checker: for `N == 2`, feasible iff `A == B` or `(A_2 - 1, A_1 + 1) == (B_1, B_2)`; for `N >= 3`, feasible iff `sum(A) == sum(B)` (proven sufficient via 4-op/6-op unit-transfer gadgets).
  - **`Yes`/`No` casing**: Accepted case-insensitively (`Yes`/`YES`/`yes`, `No`/`NO`/`no`) as standard competitive-programming friendliness; extra tokens after `No` are rejected.
  - **Operation count cap**: Operations are simulated on the fly in `O(N)` memory; `M` is bounded to `0 <= M <= 10,000,000` to prevent hangs on adversarial `M = 10^{18}`.
  - **Edge cases**: Correct `No` earns `100`; valid `M = 0` earns `100`; if `m_std == 0`, valid `M = 0` earns `100` and `M > 0` earns `0`.
