# Checker decisions

Every problem has `checkers/<id>/check.cpp` (C++17; compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`), a shared defensive tokenizer `checkers/<id>/tok.h`
(an identical copy in each directory so each directory is self-contained), and, where the score
needs a stored value, `checkers/<id>/ref/<case>.ref`.

Call: `check <input> <contestant output> <reference file>`. The last stdout line is always
`POINTS x` with `x` in [0,100] (printed with 12 decimals); the line before it is a short
human-readable verdict. Exit code is always 0.

## Conventions shared by all checkers

* **Tokenisation.** Output is read as a stream of whitespace-separated tokens (space, tab, CR, LF,
  VT, FF). Line structure is not enforced: a contestant may put numbers on one line or many.
  The file is streamed with a fixed 64 KiB buffer; it is never loaded whole, and over-long
  tokens are rejected without being stored. Huge, binary or NUL-containing files are therefore
  harmless.
* **Integers** must match `[+-]?[0-9]+` (leading zeros allowed) and lie in the documented range;
  `1.0`, `1e3`, `0x10` are rejected where an integer is expected.
* **Reals** (problems 42 and 48) accept the decimal/exponent forms parsed by `strtod`, but
  `inf`, `nan`, and hex floats are rejected. Values that overflow to infinity (e.g. `1e999`) are
  rejected.
* **Exact token count.** The required number of tokens must be present, and anything after them
  (other than whitespace) makes the output invalid. The statements all specify a complete
  format, and two of them (48, 183) say so explicitly. This is the strict choice; it rejects
  e.g. debugging text printed after the answer.
* **Invalid output → 0 points.** Malformed tokens, missing tokens, out-of-range values,
  infeasible answers and wrong claims all score 0. Scores are clamped to [0,100], and NaN
  becomes 0.
* **Score formula.** In each case it is the statement's piecewise rule: the linear "lower band"
  up to 60 at the reference, then `min(100, 60 + ln r)` above it.
* **References.** "Stored" reference values that the statement does not define are not
  available in the input data, so I produced them myself (details per problem). The general
  rule I used: **the reference is the best validated value I obtained** with my own solvers
  and the provided example solutions (`ref_A`), with moderate compute. The scoring gives
  60 points at the reference and only a logarithmic bonus above it, which presupposes a strong
  reference; a weak one would compress every decent submission to ≈60. Every stored reference
  value was re-validated by the checker itself from an actual solution file. Exceptions are
  noted (111, 247's feasibility, 42's table).
* The provided `ref_A` "correct answers" are **not** all correct. For 247 it answers "No" on 14
  reachable instances; for 111 test 2 its set is one element short of ⌊√(n/2)⌋; for 229 it
  over-claims the LIS on tests 1, 6, 7. The checkers judge them by the statements, not by
  `ref_A`.

---

## 111 — Distinct pairwise XOR set

* **Validity:** `m` is in [0, n]; then exactly `m` distinct integers in [1, n]; all
  `m(m-1)/2` pairwise XORs must be distinct; and **`m ≥ ⌊√(n/2)⌋` is enforced**. Condition 2 of
  the statement ("|S| ≥ floor(sqrt(n/2))") and the note "you only need m ≥ floor(sqrt(n/2))"
  make it part of feasibility. A shorter set therefore scores 0 even though the generic lower
  band would give 60·X/R.
* `⌊√(n/2)⌋` is computed exactly as `isqrt(⌊n/2⌋)`; the two are equal because perfect squares
  are integers.
* **Reference R = ⌊√(n/2)⌋.** This is an exception to the "best found" rule. The statement says
  a set of this size is all that is needed, and the sample's answer has exactly this size. So a
  set meeting the bound earns 60, and larger sets earn `60+ln(X/R)`. For example, the
  (x, x³) construction over GF(2¹²) on test 5 gives 2403 vs R = 2219, which is 60.08. The value
  is stored in `ref/<case>.ref`; if the file is missing the checker computes it.
* Efficiency: a pigeonhole test rejects `m(m-1)/2 > 2^bits − 1` before reading anything. The
  XOR check uses a 2^bits bitset (≤ 2 MiB) with O(m²) ≤ 17M pair operations.
* `ref_A` scores 60 on 9 tests and 0 on test 2 (2047 < 2048).

## 183 — Maximum independent set

* **Validity:** exactly N tokens, each `0` or `1`, then end of file. No edge may have both
  endpoints selected. Duplicate edges are harmless.
* **Reference R** = best independent set found, per test:
  4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 (tests 1–10).
  - Found by an ARW-style iterated local search (free insertions, (1,2)-swaps, forced-insertion
    perturbations), 60 s × several seeds. Starts were a static-degree greedy, a dynamic
    min-degree greedy, and `ref_A`'s output (randomised degeneracy ordering).
  - The random-looking graphs contain a planted independent set of size ⌊0.42·N⌋, invisible to
    degree-based greedy. Seeded with `ref_A`'s degeneracy-ordering solution, the ILS finds
    exactly ⌊0.42·N⌋ on all seven and never exceeds it.
  - The three structured dense graphs (tests 5–7) gave the same value on every seed.
  - Solutions achieving every R were validated by this checker.
* Score: `60·K/R` up to 60, then `60+ln(K/R)`; K = 0 gives 0.

## 205 — Bracket sequence transformation

* **Validity:**
  - `Q` must be an integer in [0, 3n]. The statement's "must not exceed 3n" is a hard limit, and
    Q = 3n scores 0 anyway.
  - Then Q pairs `op x` with op in 1..6. Op 5 and op 6 may each be used at most twice.
  - Every operation must match its pattern exactly at x, where x is 0-based and is the
    position of the pattern's leftmost '('.
  - After all operations, the sequence must equal s2.
  - For op 5, `0 ≤ x ≤ len`; for op 6, `s[x..x+1] = "()"`. The length may change in between
    because of ops 5/6.
* **How patterns are checked.** Since A, B, C are balanced, every pattern is determined by
  bracket matching from x. Each op turns out to be one or two moves of a single '(':
  - op 4: `(A)(B)(C)` → the '(' after `(A)` moves to x.
  - op 1: `(((A)B)C)` → remove s[x], insert '(' before C.
  - op 2: `((A)(B)C)` → remove the '(' of `(B)`, insert '(' before C.
  - op 3: `(A)((B)C)` → an op-4 move followed by an op-2 move.
* The sequence lives in an implicit treap (size / sum / min-prefix), so matching, reading,
  inserting and erasing all cost O(log n). 3·10⁵ operations at n = 10⁵ take about 1 s CPU.
* Verified against an independent brute force on 1500 random small cases (0 mismatches). The
  brute force matches the four patterns literally by enumerating all A, B, C splits.
* No reference is needed (formula in n): Q = 0 with s1 = s2 gives 100; otherwise
  `P_low = 60·max(0,(3n−Q)/(1.1n))`, then `60+ln(1.9n/Q)`.
* No `ref_A` solution was provided for 205; the checker was tested with generated sequences.

## 207 — Sorting against Jerry

* **Validity:**
  - `R` must be in [0, M], followed by R pairs `u v` with 0 ≤ u, v < N; u = v is a legal dummy
    swap.
  - Simulate R rounds (Jerry's swap, then the contestant's); the array must end sorted.
  - The final token V **must equal R·Σ|u−v|** (computed in int64). A wrong V is a wrong output,
    because the statement defines V exactly and asks for it to be printed.
* **References `B H`** (`ref/<case>.ref`):
  - **B (baseline)** = V of a simple deterministic strategy. It plays the minimum feasible
    number of rounds R0 (binary search on `need(R) ≤ R`, which is monotone). In each round,
    after Jerry's move, it fixes the smallest misplaced index by swapping in the element that
    belongs there.
  - **H (best_value)** = best V I found, the minimum over `ref_A` and three strategies of mine,
    all run with R = R0:
    - (i) Min-gap: each round, swap the two closest positions lying in the same cycle of the
      current-vs-target permutation. Cycles are maintained under Jerry's relabelling, with
      small-to-large splitting.
    - (ii) Global cheapest "fix" move: swap p with the position of the element that belongs at p.
    - (iii) Among the 256 smallest same-cycle gaps, pick the one with the best cost/efficiency
      trade-off, where efficiency measures how much the swap moves both elements toward their
      targets. This was best, about 1.3% under (i).
  - Extra rounds with skipping of expensive swaps never helped. All strategies land near the
    "total displacement/2" barrier, so H is plausibly close to what simple strategies achieve.
  - Values (`B H`): test 1 `2697522973056030 1057724687558847`;
    test 2 `2693021990663922 1057778119548156`; test 3 `2706135243433875 1053143098427860`.
  - `ref_A` scores 55.0–55.3; the naive baseline scores 0.
* Score: V = 0 gives 100; otherwise `60·max(0,(B−V)/(B−H))`, then `60+ln(H/V)`. If B ≤ H were
  ever given, only the upper branch is used.

## 229 — LIS after ten range additions

* **Validity:**
  - First token: the claimed length (integer in [0, n]).
  - Then **exactly 10** triples `l r d` with 1 ≤ l ≤ r ≤ n and |d| ≤ x. The statement asks for
    11 lines, and d = 0 makes padding always possible.
  - Then end of file.
* The checker applies the additions (difference array, int64) and computes the strict LIS in
  O(n log n).
* **Claim vs. actual:** the claimed length must not exceed the LIS that the listed operations
  actually produce. An over-claim is a false answer and scores 0. A claim at or below the
  achieved LIS is scored on the **claimed** value: the first line is the answer, and the
  operations are its certificate.
  - Alternatives considered: requiring equality, or ignoring the claim and scoring the actual
    LIS. They differ only for wrong or under-stated claims.
  - `ref_A` over-claims on tests 1, 6, 7 (e.g. 99998 vs 99989 on test 6), so it gets 0 there.
* No reference is needed: `P_low = 100·len/n`, then `60+ln(len/(0.6n))` (≤ 60.51).

## 247 — A_i ← A_j − 1, A_j ← A_i + 1

* **Feasibility is decided exactly by the checker** (the `ref` file only supplies m_std).
  - The sum is invariant.
  - For N ≥ 3, every equal-sum target is reachable. With `c_k = A_k − k`, an adjacent op swaps
    two c-labels, and op (1,3) moves one unit between labels.
  - For N = 2 only `(A1,A2)` and `(A2−1, A1+1)` are reachable.
  - Brute-force BFS over all N ≤ 4 instances with values 1..3 confirms this.
  - Tests 11–15 are "No" (sums differ); all other tests are "Yes".
* **Output:**
  - `Yes`/`No` (case-insensitive). A correct `No` scores 100. A wrong `No`, or `Yes` on an
    unreachable instance, scores 0.
  - After `Yes`: M, then M pairs with 1 ≤ i < j ≤ N (i < j required, as stated). Simulate; A must
    equal B; nothing may follow.
  - M = 0 (valid only if A = B) scores 100. If m_std = 0, any positive M scores 0.
  - Any M ≥ 2·m_std scores 0 whatever follows, so the checker stops there without reading the
    list.
* **Reference m_std** = fewest operations I found (validated sequences). Two solvers ran with
  several seeds:
  - (a) A left-to-right fixer: it brings a token with the right value to each position via a
    BFS shortest path over (position, value), then solves the last three positions exactly by
    BFS.
  - (b) An assignment-guided solver. It keeps a min-cost token→target assignment (Hungarian),
    using the exact single-token move count with room limits as cost. It greedily applies ops
    that decrease total remaining moves, re-plans when stuck, and falls back to (a).
  - For the N = 5 test, an IDA* search with the room-aware assignment bound was also run. It
    proved that no sequence of ≤ 22 operations exists, so the optimum there is 23–25.
  - The values are 1.0–1.6× the room-aware assignment lower bound (LB); a better solution gets
    the small bonus `60+ln(m_std/m)`.

  | test | m_std | LB | test | m_std | LB |
  |---|---|---|---|---|---|
  | 1 | 227 | 154 | 9 | 375 | 257 |
  | 2 | 335 | 213 | 10 | 346 | 229 |
  | 3 | 351 | 258 | 16 | 62 | 60 |
  | 4 | 423 | 304 | 17 | 186 | 130 |
  | 5 | 417 | 298 | 18 | 7 | 7 (optimal) |
  | 6 | 398 | 268 | 19 | 25 | 17 (IDA*: ≥ 23) |
  | 7 | 274 | 180 | 20 | 966 | 743 |
  | 8 | 362 | 249 | 11–15 | "No" | – |

* `ref_A` scores 100 on tests 11–15 (correct "No"), 0 on the 14 reachable tests where it
  answers "No", and 8.57 on test 18 (13 ops vs m_std = 7). Mean 25.4.

## 27 — Rectangle-free grid points

* **Validity:**
  - k in [0, nm], then k distinct points within the grid.
  - No axis-parallel rectangle. This is checked by enumerating, for each line of the long
    dimension, the pairs of its points' coordinates in the short dimension, and stopping at the
    first repeated pair. That takes at most s(s−1)/2+1 pairs, s = min(n, m) ≤ 316.
  - Fuzzed against a brute force (400 random grids, 0 mismatches).
* No reference: `U = ⌊min(n√m+m, m√n+n, nm)⌋`, computed exactly with integer square roots
  (`⌊n√m⌋ = isqrt(n²m)`). Then `L = 100·min(1, k/(1.5U))`, then `60+ln(k/(0.9U))`.

## 42 — Unit squares in a square

* **Validity:**
  - L is a finite real > 0, followed by exactly n triples, then end of file. Angles must
    satisfy 0 ≤ a < 180 exactly; no tolerance is given, so e.g. 180 or −1e−9 is rejected.
  - **Containment:** maximum outward violation `max(h−x, x+h−L, h−y, y+h−L) ≤ 1e−7` with
    `h = (|cos|+|sin|)/2`.
  - **Overlap:** the separating-axis test on the 4 edge normals. Two squares are accepted iff
    the largest projected gap is ≥ −1e−7, i.e. penetration depth ≤ 1e−7. For convex polygons
    this equals the statement's "signed distance between boundaries ≥ −1e−7".
  - Cross-checked against exact polygon clipping on 1500 random pairs (0 mismatches).
  - Neighbour search uses a 1.5-sized cell grid. A cell with > 16 centres is rejected
    immediately: valid packings have centre distance ≥ 1 − 1e−7 because of the inscribed
    disks, so a cell holds at most 7.
  - L > 1e15 is scored 0 without the pair check; such outputs would score < 1e−9 anyway.
* **Objective x = the claimed L** (the statement says "Let x be L").
* **s(n):** for n ≤ 100, the recorded best-known side length; for n > 100,
  `s(n) = 2·s(⌈n/4⌉)` recursively. Square n uses the exact rule `100 if L ≤ √n + 1e−12 else 0`.
  - No data file was provided, so the table of best-known values (Friedman's "squares in
    squares" records) is **reproduced from memory**. Exact closed forms are used where known:
    2+1/√2, 3+1/√2, 7/2+√7/2, 3+4√2/3, 7/2+3√2/2, 5+1/√2, 3+2√2, k+1/√2. Everything in
    [k²−k, k²] is k.
  - **Uncertain entries:** the 4-decimal values, especially s(55)=7.9871, s(66)=8.6213,
    s(68)=8.7731, s(85)=9.7471, s(89)=9.9871, may be off by up to a few hundredths.
  - Impact: on the small-n tests using them (68, 89), an error of 0.03 changes a score by about
    0.2 points. For the large-n tests, contestants beat s(n) (the recursion is weaker than
    ⌈√n⌉), so the score is `60+ln(s/L)` and the effect is < 0.005 points.
  - The per-test values are in `ref/<case>.ref`; the same table is embedded as a fallback.

## 48 — Spheres in a cube

* **Validity:**
  - Exactly n triples of finite reals, then end of file ("no additional text is allowed").
  - Each coordinate must lie in [−1e−12, 1+1e−12]. A coordinate inside that tolerance but
    outside [0,1] makes its face distance negative, hence a radius ≤ 0 and 0 points.
  - The radius is computed exactly as stated in doubles:
    `min(½·min‖ci−cj‖, min face distance)`.
  - It is O(n²) for n ≤ 50000; n ≤ 4096 in the tests, which takes well under 0.1 s.
  - Above 50000, a grid with cell 2·(3/(4πn))^{1/3} is used. A cell with > 64 centres forces a
    radius below the simple-cubic baseline, so it scores 0.
* **References `B R`:**
  - **B** = simple cubic grid radius `1/(2⌈n^{1/3}⌉)`.
  - **R** = best radius found. Sources: an inflation optimiser (raise the target radius, relax
    overlaps with FIRE energy minimisation, keep improvements), started from random
    configurations, correctly scaled SC/BCC/FCC lattices trimmed to n, and `ref_A`'s
    configuration; plus the provided `ref_A` output itself.
  - For n = 2 and n = 5 the known optimum is used in closed form: √3/(2(1+√3)) and
    √5/(4+2√5).
  - When R ≤ B + 1e−15 (here n = 8, and any n where nothing beat the cubic grid), the separate
    rule applies: 60 if ρ + 1e−18 ≥ R, else 0.
  - R was recomputed in double precision from the best configuration file with exactly the
    checker's formula, so that file scores exactly 60.
  - For n = 1024 and 4096 the clean FCC lattice (trimmed) was the best I found. The machine was
    heavily loaded and the optimiser got little CPU, so large-n references are the least
    polished. A contestant beating them gets only `60+ln(x/R)`.

  | n | B | R | n | B | R |
  |---|---|---|---|---|---|
  | 2 | 0.25 | 0.316987298107781 (optimal) | 100 | 0.1 | 0.110240604605771 |
  | 5 | 0.25 | 0.263932022500210 (optimal) | 171 | 0.083333 | 0.095371784915273 |
  | 8 | 0.25 | 0.25 (= B, separate rule) | 256 | 0.071429 | 0.081997180683255 |
  | 13 | 0.166667 | 0.207106781186548 | 375 | 0.0625 | 0.072445301221091 |
  | 24 | 0.166667 | 0.170540688700986 | 729 | 0.055556 | 0.057900858074227 |
  | 35 | 0.125 | 0.151668522645205 | 1024 | 0.045455 | 0.052713249114356 |
  | 48 | 0.125 | 0.139958844036608 | 4096 | 0.03125 | 0.033020441265656 |
  | 64 | 0.125 | 0.126464877851147 | | | |

* `ref_A` (best of SC/BCC/FCC clusters) averages 26.5. It scores 0 where it only matches the
  cubic grid (n = 5, 24, 64, 171, 729).

## 83 — Completely multiplicative ±1 function

* **Validity:** exactly n integers, each 1 or −1, then end of file. f(1) = 1 is required, since
  f(1) = f(1)². Then f(i) = f(p)·f(i/p) for p = spf(i), for all composite i; by induction this
  is complete multiplicativity on [1, n].
* **Reference R = 6.**
  - The classical base-3 construction (f(3) = −1, f(p) = χ₃(p) otherwise) has
    S(k) = Σ_j (−1)^j [digit_j(k) = 1], hence max |S| = 7 for n = 10⁶. The value 7 is reached
    only above 3¹².
  - A DP over sign flips of primes in (n/2, n] (each flip shifts S by ±2 on [p, n]) removes
    every ±7 and gives max |S| = 6. That function is validated by the checker.
  - Lower values exist in principle (≥ 4 is forced, since multiplicative discrepancy 3 is
    impossible beyond 127645) but were not found with modest effort. 6 is the best I
    established.
  - Consequences: the classical construction scores 51.4; `ref_A`'s greedy (M ≈ 47–50) scores
    ≈7.2–7.7. The checker falls back to R = 6 if the ref file is missing.

---

## Testing performed

* Every checker was compiled with the exact command and run on all `ref_A` outputs and my own
  solutions.
* Every checker was also run against adversarial files: empty, whitespace-only, text, 100 KB of
  random bytes, NUL bytes, a 5000-digit number, nan/inf, a 60 MB file of `1`s, and a single
  30 MB token. All scored 0 with a well-formed final line, used < 10 MB, and finished in well
  under 1 s.
* Problem-specific fuzzing was cross-checked against independent brute forces: 27
  (rectangles), 229 (LIS and claims), 205 (literal pattern matching), 42 (polygon clipping),
  207 (tiny games), 247 (reachability).
* All checkers were also built with `-Wall -Wextra` (no warnings) and with ASan+UBSan. The
  adversarial files, all `ref_A` outputs and the 27/205/229 fuzzers ran clean under the
  sanitizers.
* Worst observed checker cost on official-size data: 205 with 3·10⁵ operations at n = 10⁵
  about 0.8–1.0 s CPU and 18 MB; every other checker < 0.1 s CPU and < 16 MB.
* Mean score of the provided `ref_A` solutions under these checkers: 111: 54.0, 183: 48.4,
  205: no solution provided, 207: 55.2, 229: 30.1, 247: 25.4, 27: 32.7, 42: 59.0, 48: 26.5,
  83: 7.2.
* My own reference solutions, which exist for 111, 183, 207, 247, 48 and 83, score:
  - 60 on every test of 183, 207, 48 and 83;
  - 60.13 on 111, because sets larger than ⌊√(n/2)⌋ get the log bonus;
  - 60 on every reachable 247 test, and 100 on its "No" tests.

## Known limitations / imperfect parts

* **42:** some s(n) table entries are from memory (see above).
* **83, 183, 207, 247, 48:** the stored reference is "best I found", not the (unavailable)
  original stored value. Scores relative to the true original references could differ. The
  checkers' validity logic does not depend on these values.
