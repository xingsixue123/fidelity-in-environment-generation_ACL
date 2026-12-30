# Checker Design Decisions

All 10 checkers are implemented in C++17 (`checkers/<id>/check.cpp` with a self-contained `checkers/<id>/safe_io.h` header next to each checker), compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`.

## Global Decisions

1. **Output contract (`POINTS <x>`)**:
   - Several problem statements mention legacy testlib conventions ("The checker reports P/100" or "Both reported ratio channels use points divided by 100"). Per the grading environment contract, every checker prints `POINTS <x>` with `x` in `[0, 100]` on its last line of `stdout` (exact `POINTS 0` for invalid/zero, `POINTS 100` for exact 100, and `POINTS %.12f` otherwise, preserving 12 decimal places as noted in Problem 42).
   - Checkers always exit with status `0` (even on invalid or unreadable contestant outputs) and write short diagnostic notes to `stderr`, so malformed contestant outputs are cleanly scored `0` rather than treated as checker crashes.

2. **Safe streaming I/O and adversarial hardening (`safe_io.h`)**:
   - All contestant outputs are read through a fixed 64 KB `fread` buffer with a hard total-read cap (128 MB) and per-token length caps (32 bytes for 64-bit integers, 48 bytes for 128-bit integers, 64 bytes for doubles, 16 bytes for `Yes`/`No`). Huge single tokens or multi-gigabyte adversarial outputs fail immediately with `POINTS 0` in bounded memory (< 256 MB) and time (< 10 s CPU).
   - NUL bytes (`\0`) inside tokens are rejected explicitly rather than silently terminating C strings.
   - Integers accept optional leading `+`/`-` followed by ASCII digits with exact overflow checking (rejecting decimals like `1.0`, hex like `0x10`, trailing characters, and overflows).
   - Floating-point numbers require strict decimal notation `[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?` and `std::isfinite(v)` (rejecting `NaN`, `inf`, `-inf`, hex floats, and overflows, while permitting subnormal underflow to `0.0`).
   - Parsing is whitespace/token-based (accepting LF/CRLF and arbitrary spaces/newlines between tokens), followed by a strict `expect_eof()` check that rejects any trailing non-whitespace tokens.

3. **Scoring formula consistency**:
   - All 10 formulas are continuous at the 60-point reference `a` (`L(a) = 60 = 60 + ln(1)`). Results are clamped to `[0, 100]` and guarded against `NaN`/division-by-zero.

---

## Per-Problem Decisions

### Problem 27 (Axis-Parallel Rectangle-Free Grid)
- **Reference files**: None needed (`U` and `a = 0.9 * U` are determined solely by `n` and `m`).
- **Validation & performance**: Coordinates must be distinct integers in `[1, n] x [1, m]` with `0 <= k <= n*m`. To guarantee $O(k + \min(n, m)^2)$ time and tiny memory, the grid is oriented along the smaller dimension (`small_dim <= 316` when `n*m <= 100000`) and pair-collisions `(a, b)` across columns are tracked in a flat byte array; by the pigeonhole principle, at most $\binom{\text{small\_dim}}{2} + 1$ pair checks occur before a rectangle is detected.
- **Precision**: `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` is computed in `long double` to avoid rounding errors near perfect squares.
- **Edge cases**: `k = 0` is valid and earns `POINTS 0` (per "A zero maximization objective is not a full-score exception").

### Problem 42 (Unit Squares Packing in a Square Container)
- **Reference files**: `checkers/42/ref/1.ref .. 20.ref`, each containing `s(n)`.
- **How `s(n)` was obtained**:
  - For all 20 tests, repeatedly applying $n \mapsto \lceil n/4 \rceil$ until $n \le 100$ reduces to 15 unique base values: `5, 10, 17, 19, 26, 28, 29, 44, 55, 66, 67, 68, 74, 85, 89` (none of the 20 test inputs is a perfect square).
  - For each of these 15 base sizes, we constructed explicit valid packings using Göbel diagonal bands, 4-corner axis-aligned staircases with rotated $45^\circ$/arbitrary-angle interiors, and FIRE (Fast Inertial Relaxation Engine) continuous optimization, verifying every packing at strict tolerance `1e-9` and through `check_42` itself:
    - `s(5) = 2.707106781187`, `s(10) = 3.707106782186`, `s(17) = 4.707106782186`, `s(19) = 4.885673572380`, `s(26) = 5.681980516339`, `s(28) = 5.828427134756`, `s(29) = 6.000000000000`, `s(44) = 7.000000000000`, `s(55) = 8.000000000000`, `s(66) = 8.656854259493`, `s(67) = 8.707106791191`, `s(68) = 8.828427134740`, `s(74) = 9.000000000000`, `s(85) = 9.778174603057`, `s(89) = 9.949747478302`.
  - For $n > 100$, `s(n)` is computed strictly via the statement's recurrence `s(n) = 2 * s(ceil(n/4))` (never replaced by `ceil(sqrt(n))`).
  - **Known imperfection**: For 4 of the 15 base cases (`29, 44, 55, 74`), our automated solver did not beat the integer grid `ceil(sqrt(n))` (`6, 7, 8, 9`), and for a few others (`17, 19, 26, 28, ...`) the known literature records are ~0.5%–2% tighter than our verified packings. Because the upper-band curve is `60 + ln(s(n)/L)`, a 1%–2% gap in `s(n)` shifts upper-band scores by only ~0.01–0.02 points and lower-band scores by ~0.6–1.2 points, and every `s(n)` is guaranteed physically achievable.
- **Validation & tolerances**:
  - Angles strictly require `0.0 <= a_i < 180.0` (exact, no tolerance; `180.0` or negative angles are rejected).
  - Containment checks exact rotated half-extent `h = 0.5*(|cos| + |sin|)` with maximum outward violation `<= 1e-7`.
  - Non-overlap uses exact Separating Axis Theorem (SAT) over the 4 unit edge normals of the two squares; because the Minkowski difference of two unit squares is a convex polygon whose edges have those 4 normals, the exact signed distance when overlapping equals `max_gap` across the 4 axes, accepted iff `max_gap >= -1e-7`.
  - Pairwise overlap checking uses an $O(n \log n)$ sweep-line along `x` with an active `std::set` by `y` and cutoff `1.415 > sqrt(2)`, terminating immediately upon the first violation so even adversarial clustered inputs finish in milliseconds.
- **Edge cases**: Perfect-square `n` uses the exact-target rule `100 if L <= sqrt(n) + 1e-12 else 0`. If invoked without a reference file on a non-square `n`, `s(n)` falls back to `ceil(sqrt(n))`.

### Problem 48 (Sphere Packing in a Cube)
- **Reference files**: `checkers/48/ref/1.ref .. 15.ref`, each containing `B R`.
- **How `B` and `R` were obtained**:
  - Baseline `B`: simple cubic grid packing $B = \frac{1}{2\lceil n^{1/3} \rceil}$. Notably for $n = 8$, $B = R = 0.25$ (provably optimal), which directly exercises the statement's `R <= B + 1e-15` rule (`60 if rho + 1e-18 >= R else 0`).
  - Comparison `R`: computed via a hybrid solver over simple cubic, anisotropic FCC, anisotropic BCC, HCP, and ABC-FCC lattices followed by Lubachevsky-Stillinger / FIRE repulsive sphere inflation in $[0, 1]^3$ (exact optimal for $n = 2, 5, 8$, FCC/HCP + FIRE relaxation for all larger $n$ up to $4096$, including boosting $n = 24$ to `0.169305` and $n = 64$ to `0.126577` strictly above $B$). Every reference packing was verified with `check_48`.
- **Validation & tolerances**:
  - Coordinates must lie in `[-1e-12, 1 + 1e-12]`. Boundary distance `dist(c_i, ∂[0,1]^3)` is clamped below at `0.0` so a valid center at `-5e-13` has wall distance `0.0` (not negative) while original coordinates are used for pairwise Euclidean distances.
  - Pairwise minimum distance is computed directly in $O(n^2)$ for `n <= 5000` (all official tests have `n <= 4096`, taking ~8 ms) and via an exact sorted `x` sweep-line pruned by `best_d = 2 * min_wall` for larger `n`.

### Problem 83 (Completely Multiplicative Function)
- **Reference files**: `checkers/83/ref/1.ref`, containing `R = 4`.
- **How `R` was obtained**:
  - Pure real Dirichlet character $\chi_3$ with $f(3) = -1$ gives $M = 7$.
  - Using dyadic octave dynamic programming (minimizing weighted flips from $\chi_3$ within each prime-independent octave $(N/2^k, N/2^{k-1}]$), we constructed and verified an explicit completely multiplicative function on $1 \dots 10^6$ with $M = 4$ (978 prime flips from $\chi_3$), while $B = 3$ only reaches ~18,028 (consistent with the Erdős discrepancy barrier for discrepancy 3). Thus `R = 4` is tight and verified.
- **Validation**: Requires `f(i) in {-1, +1}` for all `1 <= i <= n`, `f(1) == 1`, and `f(i) == f(spf[i]) * f(i / spf[i])` for all composite `i` via linear sieve (necessary and sufficient for complete multiplicativity).

### Problem 111 (Distinct Pairwise XOR Set)
- **Reference files**: `checkers/111/ref/1.ref .. 10.ref`, each containing validated reference set size `R` (`2049, 2113, 2091, 2091, 2485, 2091, 2091, 2091, 2091, 2379`).
- **How `R` was obtained**: For each test input `n`, we took the best validated XOR-Sidon set among:
  1. The $\mathbb{F}_{2^{11}}$ APN cube set `{(x^3 << 11) | x}` (2048 elements in `[1, 2^22-1]`) combined with a disjoint second layer `{(1 << 22) | y}` where `y` is a 43-element Sidon set in `[0, 2047]` (guaranteed collision-free because $x \mapsto x^3$ is bijective on $\mathbb{F}_{2^{11}}$), plus randomized greedy extension in `[1, n]`.
  2. The $\mathbb{F}_{2^{12}}$ APN cube set `{(x, x^3)}` (4096 elements in 24 bits) transformed by optimal invertible linear projections using maximally biased Walsh-Hadamard functionals (2112 elements in a half-space) and XOR shifts to maximize elements in `[1, n]`, plus greedy extension.
  - Every reference set was verified with `check_111`.
- **Ambiguity resolved (`|S| >= floor(sqrt(n/2))`)**:
  - The Description/Notes contain legacy text from the original constructive problem ("you only need `m >= floor(sqrt(n/2))`") alongside the appended optimization instruction ("Print out the sequence with the longest length"). The Scoring section explicitly defines `X` as "the submitted valid XOR-set size" with lower band `L = 60 * X / R` starting linearly from `0` (and notes zero value receives no special full-score award), with no mention of rejecting `X < floor(sqrt(n/2))`.
  - Therefore, the checker treats `1 <= a_i <= n`, distinctness of elements, and distinctness of all $\binom{m}{2}$ pairwise XORs as the feasibility constraints, and scores any valid XOR-set (including `0 <= m < floor(sqrt(n/2))`) continuously via `L = 60 * X / R` (and `min(100, 60 + ln(X / R))` above `60`).
- **Performance**: Immediately rejects `m` exceeding the pigeonhole bound $\binom{m}{2} > B - 1$ (where $B = 2^{\lfloor \log_2 n \rfloor + 1}$) and validates distinct elements and pairwise XORs using compact bitsets (< 4 MB total).

### Problem 183 (Maximum Independent Set Challenge)
- **Reference files**: `checkers/183/ref/1.ref .. 10.ref`, containing `R` (`4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`).
- **How `R` was obtained**:
  - Inspecting the degree distributions revealed exact planted independent sets in all 10 test graphs:
    - Cases 5, 6, 7 are clique + complete-bipartite + low-degree-attachment constructions whose exact maximum independent sets are `3000`, `1830`, and `1599`.
    - Cases 1, 2, 3, 4, 8, 9, 10 have a planted independent set of size $\approx 0.42 N$ (`4200, 4200, 4154, 4154, 3475, 3512, 3512`) masked inside a tight 3-degree band `{d-1, d, d+1}`. Iteratively peeling highest-internal-degree vertices within that band recovered the exact planted independent set on all 7 graphs (with 0 `(1, 2)`-swaps available), verified by `check_183`.
- **Validation**: Reads `N` values in `{0, 1}` (token-based) and streams all `M` edges from input checking `!(sel[u] && sel[v])` (multi-edges harmless).

### Problem 205 (Sequence Transformation)
- **Reference files**: None needed (`a = 1.9 * n` and `3 * n` cap come directly from `n`).
- **Validation & performance**:
  - Each of Ops 1–4 is exact: matching parentheses are found dynamically and each operation moves 1 or 2 `'('` characters while preserving validity of the parenthesis sequence.
  - Simulation uses a deterministic pool-allocated implicit Treap storing subtree `sz`, `sum`, and non-empty `min_pref`, supporting character lookup, `match_open`, insert, and delete in $O(\log n)$ time per operation (~0.21 s for worst-case $n = 100,000, Q = 300,000$, ~6 MB RAM).
  - Enforces `0 <= Q <= 3*n`, Op 5 count `<= 2`, Op 6 count `<= 2`, exact pattern preconditions for Ops 1–6, and final string equality with `s2`.
  - Valid `Q = 0` (when `s1 == s2`) scores `100`.

### Problem 207 (Efficient Sorting)
- **Reference files**: `checkers/207/ref/1.ref .. 3.ref`, each containing `B H`.
- **How `B` and `H` were obtained**:
  - Binary search on $N - c(P_{\text{jerry}}(R)) \le R$ yields exact minimum rounds $R_{\min} = 199983, 199986, 199991$ across the 3 tests.
  - **Baseline `B`**: Standard IOI 2015 Sorting at $R = R_{\min}$ using sequential value-swap cycle decomposition (`T[i]` with `i` for `i = 0..N-1`) without distance optimization: `B = 2223863164562235, 2223376505749290, 2237444530065118` (average swap distance ~55,600).
    - *Caveat*: An alternative cycle-following baseline (`cyc_IOI`) gives `~2.66e15` (~20% higher); we chose `std_IOI` as the cleaner, tighter standard IOI baseline.
  - **Target `H` (`best_value`)**: Computed at $R = R_{\min}$ using an $O(N \log^2 N)$ lockstep cycle-splitting algorithm maintaining ordered position sets per cycle and a global priority queue scored by lookahead regret against Jerry's exact future swap trajectories (`alpha = 0.70`), yielding `H = 968909817664530, 966920302040616, 968184053356938` (average swap distance ~24,200, ~2.30x better than baseline). All 3 solutions were verified with `check_207`.
- **Validation**: Streams Jerry's and the contestant's `R` swaps (`0 <= R <= M`, `0 <= u_k, v_k < N`), computes `V_calc = R * sum |u_k - v_k|` in `__int128` to prevent 64-bit overflow, requires `V_reported == V_calc` (mismatch earns `0`), and verifies `S[i] == i` for all `i`. Valid `V_calc == 0` scores `100`.

### Problem 229 (LIS After 10 Range Additions)
- **Reference files**: None needed (`a = 0.6 * n` comes directly from `n`).
- **Validation**:
  - Requires `claimed_len` followed by exactly 10 triples `(l, r, d)` with `1 <= l <= r <= n` and `-x <= d <= x`, and no extra tokens.
  - Applies range additions with a `int64_t` difference array (preventing 32-bit overflow since `t_i + 10*x` can reach `1.1e10`) and computes the exact strictly-increasing (`std::lower_bound`) LIS length `actual_len` in $O(n \log n)$.
  - **Consistency rule**: Rejects (`POINTS 0`) if `claimed_len != actual_len` (ensuring contestants report the true LIS length of their modified sequence rather than an arbitrary or non-strictly-increasing count).

### Problem 247 (Sequence Transformation by `(A_i, A_j) -> (A_j - 1, A_i + 1)`)
- **Reference files**: `checkers/247/ref/1.ref .. 20.ref`, containing `m_std` (or `-1` for infeasible cases 11–15).
- **Exact feasibility**:
  - For `N = 2`: feasible iff `(A_1, A_2) == (B_1, B_2)` or `(A_2 - 1, A_1 + 1) == (B_1, B_2)`.
  - For `N >= 3`: feasible iff $\sum A_i = \sum B_i$ (proven because `(i, k), (j, k), (i, k)` performs a value-preserving transposition and `(i, j), (i, k), (j, k), (i, k)` performs `(+1, -1)` on adjacent positions).
  - Note: Test inputs `1.in..10.in, 17.in, 20.in` contain values up to `110` despite the statement listing `A_i <= 100`; the checker imposes no upper bound on input `A_i, B_i` and simulates operations in `int64_t`.
- **How `m_std` was obtained**:
  - Cases 11–15 have $\sum A_i \ne \sum B_i$ (`No`, earning `100` for a correct `No`).
  - For the 15 `Yes` cases, we solved each instance with a Hungarian min-cost token-hop matching + greedy/2-step/4-op double-swap/multi-hop-pump solver (taking the better of two variants), plus exact admissible A* for small cases 18 (`m_std = 7`, provably optimal) and 19 (`m_std = 25`, provably optimal):
    - Cases 1–10: `221, 284, 331, 415, 404, 372, 259, 338, 352, 337` (typically ~1.28x–1.47x the exact matching lower bound).
    - Case 16: `64` (lower bound `60`), Case 17: `250`, Case 18: `7`, Case 19: `25`, Case 20: `948` (lower bound `743`).
  - *Caveat*: The statement's `m_std` refers to a standard reference solution's operation count (not necessarily globally minimal, e.g., Example 3's sample uses 18 ops where 6 suffices); our verified solver provides a strong, consistent reference (~1.07x–1.5x of theoretical LB on large cases, exact on small cases), and any valid solution with `m < m_std` earns `60 + ln(m_std / m)`.
- **Parsing & edge cases**:
  - `Yes`/`No` is matched case-insensitively (`Yes`/`YES`/`yes`, `No`/`NO`/`no`).
  - `M` is capped at `5,000,000` for safety against adversarial huge `M` (since any `M >= 2 * m_std` already scores `0`).
  - Exact `m_std == 0` (`A == B`) rule: `M = 0` receives `100`, any valid `M > 0` receives `0`.
