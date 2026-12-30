# Checker Design Decisions

All 10 checkers are implemented in standalone C++17 (`checkers/<id>/check.cpp`, compiling cleanly with `g++ -O2 -std=gnu++17 -I checkers/<id>`).

## Global Conventions

- **Output protocol (`POINTS <x>`)**: Every checker prints `POINTS <x>` as its final line on stdout with `x` clamped to `[0, 100]` (`0`, `100`, or `%.10f` fixed decimal with no scientific notation) and exits with code `0`. Several statements (112, 210, 213, 225) contain legacy prose such as "The checker reports `P/100`" or "Both reported ratio channels use points divided by 100"; per the environment interface specification, all checkers report `P` directly on `[0, 100]`.
- **Defensive streaming I/O**: All checkers read contestant output through bounded buffers (`FILE*` + 64 KB buffer) without loading unbounded files into memory, reject integer overflow, trailing non-whitespace characters attached to numbers (e.g. `12abc`), NUL bytes, NaN/Inf/hex floats, and unexpected trailing tokens (except Problem 210 where the statement explicitly specifies ignoring malformed lines).
- **Boundary precision**: Where the lower-band formula `L(x) <= 60` transitions continuously to the logarithmic upper branch `60 + ln(r)` at the physical reference `a`, integer arithmetic (e.g. `2*K >= 3*N`, `5*V <= 3*W`, `5*ones <= 56`) is used to avoid floating-point boundary artifacts.

---

## Problem 6 (`worldmap`)

- **Output format**: Contestants submit a standalone `main()` matching the Sample Grader I/O format (`T` scenarios in input; for each scenario, output `P`, then `Q[0] ... Q[P-1]`, then the `P x P` color matrix `C`).
- **Line 3 blank line**: The Sample Grader notes that line 3 is intentionally blank. The checker uses whitespace-delimited token parsing, so both outputs with the blank line and outputs without it are accepted.
- **Validation**: Requires `1 <= P <= 240`, `Q[i] == P` for all `i`, all `C[i][j] in [1, N]`, every color `1..N` present at least once, every adjacent pair of distinct colors present in the input edge list, every input edge realized by at least one adjacent pair of cells, and no trailing tokens.
- **Multiple scenarios (`T > 1`)**: All 10 official test cases have `T = 1`. If `T > 1` is ever supplied, the checker validates every scenario and returns the minimum scenario score.

---

## Problem 11 (`Palindrome Path`)

- **Line & whitespace strictness**: The statement explicitly forbids trailing spaces ("Do not include any extra spaces at the end of your output") and specifies outputting an empty line/string when 0 moves are needed (`b = 1` and start = exit). The checker accepts a single line containing either `"-1"` or a string of `L`/`R`/`U`/`D` of length `0..10^6`, strips an optional `\r` (CRLF) and optional trailing blank newlines at EOF, and rejects any spaces, invalid characters, or extra non-empty lines. Both a 0-byte file and a single empty line (`\n`) are accepted as the empty move sequence `""` (which is valid iff `b == 1` and start == exit, earning 100 points).
- **Impossibility verification (`-1`)**: When the contestant outputs `"-1"`, the checker verifies impossibility rather than trusting it:
  1. It checks whether all blank cells (`'1'`) are in the same 4-connected component as `(sr, sc)`. If not (true for official tests `7.in`, `9.in`, `10.in`), no solution can exist and `"-1"` earns `100` points.
  2. If all blank cells are connected, it builds a DFS spanning walk from `(er, ec)` of length `L <= 2(b - 1)` visiting all blank cells (using reverse transitions so `v` visits all cells while `u` moves forward from `(sr, sc)`) and runs an `O(b^2)` BFS in the outside-in pair graph from `(u_end, e)` to the diagonal `{(w, w)} U {(w, fwd[d][w])}` (with fallback BFS from `(s, e)`) to verify whether a valid palindrome walk of length `<= 10^6` exists. If a valid solution exists, `"-1"` earns `0` points.

---

## Problem 15 (Prefix-Suffix Swap)

- **Lexicographically smallest reachable target**: The statement asks for the lexicographically smallest permutation reachable in at most `4n` operations (`x > 0, y > 0, x + y < n`).
  - For `n >= 4` (including all 10 official tests, which have `n = 1000`), every permutation can be sorted to `[1, 2, ..., n]` in at most `4n` operations (verified exhaustively by BFS for `n = 4` where max distance is `6 <= 16`, and constructively for `n >= 5` since any swap `(i, n-1)` takes at most 4 operations, giving `<= 4(n-1) < 4n`). Thus the required final permutation is `[1, 2, ..., n]`.
  - For the corner case `n = 3`, only `(x = 1, y = 1)` is legal (swapping `p[0]` and `p[2]`), so only `p` and `[p[2], p[1], p[0]]` are reachable; the checker sets the target to `min(p, [p[2], p[1], p[0]])`.
- **Parsing**: Standard whitespace-separated strict integer parsing (`0 <= m <= 4n`, `m` pairs `(x, y)` with `x > 0, y > 0, x + y < n`, no trailing tokens).

---

## Problem 22 (`A+B Problem` / Tree Decomposition)

- **Outer ring roads**: Computed directly from the input tree as all intersections with degree `1` in the input tree, listed in increasing numerical order `v_1 < v_2 < ... < v_k`, with undirected roads `(v_i, v_{(i mod k) + 1})`.
- **Bag validity**: Requires `1 <= K <= 4N`, `0 <= |X_i| <= 4` (empty bags are permitted as valid subsets of `{1..N}`), all elements in `[1, N]`, and pairwise distinct elements within each `X_i` (since `X_i` is a set of reported size `|X_i|`).
- **Tree & revolutionary-set verification**: Checks that the `K - 1` edges form a tree via DSU (rejecting self-loops, multi-edges, cycles, and disconnected graphs). Verifies that every tree road and outer ring road is contained in at least one bag via an open-addressing hash table. Verifies that every `S_j = {i : j in X_i}` is non-empty and induces a connected subtree of `T` in `O(N + K)` time using the forest identity: `S_j` is connected on tree `T` iff `cnt_v[j] >= 1` and `cnt_e[j] == cnt_v[j] - 1`.

---

## Problem 23 (`A=B`)

- **Test string generation from `Tid`**: The statement specifies that the checker uses `Tid` to generate multiple input strings `sSt` (`s, t` non-empty over `{a, b, c}`, `3 <= L <= 1000`) and scores each subcase separately (arithmetic mean), returning `0` if any subcase fails. Because the statement leaves the exact generator open, `check.cpp` deterministically generates **12 diverse subcases** per `Tid` using `SplitMix64(Tid ^ constant)`:
  - tiny corner cases (`L = 3..5`, cycling through `aSa`, `aSb`, `cSc`, `bSc`, `aSaa`, `abSba`, `aaSa`, `abSab`),
  - small `|s| < |t|` negative case,
  - small `|s| == |t|` exact match or 1-char mismatch (start/middle/end),
  - small overlapping/backtracking trap (`aa..ab` patterns),
  - medium random positive (start/middle/end placement) and 1-char-mutated near-miss negative,
  - medium 2-letter periodic/KMP-killer (`L ~ 120..180`),
  - medium-large random positive (`L ~ 220..300`) and multi-near-miss negative (`L ~ 280..380`),
  - large periodic/backtracking stress (`L ~ 480..580`),
  - large random positive (`L ~ 650..820`),
  - max-scale `L ~ 950..1000` (with planted near-misses, alternating positive/negative by `Tid & 1`).
  Across the 16 official tests, this exercises all corner cases and `O(L^2)` vs `O(L^3)` behavior while keeping the worst-case adversarial step budget per test file (`sum(2*C) <= ~10^7` steps) well inside the 10 s CPU limit.
- **Program parsing**: Enforces `<= 1000` instructions, allowed character set `[a-zA-Z0-9=()]`, exactly one `=` per instruction, reserved chars `=`, `(`, `)` disallowed in `string1` and `string2` (except literal `(return)` immediately after `=`), `0 <= |string1|, |string2| <= 3`. Purely empty lines (e.g., trailing newlines or leading/trailing lines from C++ raw string literals) are ignored; spaces and all other characters are rejected.
- **Execution & fast simulation**: Counts every executed rule (including `(return)`) toward `E <= 2 * max(2*L^2, 50)`, enforces string length `<= 2 * (2*L + 10)` after every step, and verifies final output is `"1"` iff `t` is a substring of `s`, else `"0"`. Uses an exact incremental 1/2/3-gram counter + 1000-bit active-rule bitset + shifted lower-bound position hints + borrow-free 64-bit SWAR search (differential-fuzz-verified against a brute-force simulator on 5,000 random A=B programs with 5,000/5,000 exact matches).
- **Imperfection / open note**: Since the original contest's private `Tid -> subcases` PRNG was not provided in the inputs, the generated subcases are our own deterministic suite seeded by `Tid`.

---

## Problem 112 (`SphereSpread`)

- **Reference values `R` (`checkers/112/ref/1.ref` .. `20.ref`)**: Because points may lie anywhere inside or on the unit ball (`x^2 + y^2 + z^2 <= 1`, not just on the surface), we computed verified 3D ball packings for all 20 official `n` values (`123..1000`) using multi-start shifted FCC and HCP lattices plus random interior starts refined by FIRE (Fast Inertial Relaxation Engine) hard-sphere overlap minimization with adaptive diameter growth, then enforced monotonicity across `n` (via verified subsets of larger packings) and verified strictly `max ||p_i|| <= 1.0`. The resulting references achieve ~88.6% (`n = 123`, `R = 0.394109`) to ~93.0% (`n = 993`, `R = 0.185404`; `n = 1000`, `R = 0.184054`) of the infinite-volume Kepler packing bound. If an empty `<reference file>` is passed for an unseen `n`, `check.cpp` falls back to a deterministic centered FCC lattice distance.
- **Tolerances & scoring objective**:
  - Unit sphere containment is checked in `long double` as `sqrt(x^2 + y^2 + z^2) <= 1 + 1e-9` (Euclidean distance tolerance `1e-9`, which also accepts any point with `x^2 + y^2 + z^2 <= 1 + 1e-9`).
  - Claimed `min_dist` must be `>= 0` and match the exact `O(n^2)` `actual` minimum pairwise distance within `1e-6 * max(1.0, actual)` (absolute or relative error `<= 1e-6`).
  - Once validated, `X = actual` (the true verified pairwise distance) is used in the scoring formula so a submission cannot gain points by inflating `min_dist` by `1e-6`.
  - Rejects `NaN`, `Inf`, and hex floating-point literals; accepts standard decimal and scientific notation (`e`/`E`).

---

## Problem 145 (`Number Loop Construction`)

- **Strict format**: Enforces exact 12 lines of 12 characters each (trailing spaces significant; `\r` stripped before `\n`; optional single trailing newline at EOF; extra blank lines rejected), spaces at all 88 non-`?` template positions, and `'0'..'3'` (input `0`) or `'1'..'3'` (input `1`) at all 56 `?` positions.
- **Exact loop counting (`c` capped at 6)**: By the Jordan Curve Theorem on planar grids, valid single non-empty simple closed loops on the `13 x 13` grid are in exact bijection with `{0 (OUT), 1 (IN)}` colorings of the `12 x 12` cells that are non-empty, avoid `2x2` checkerboards (`10/01` and `01/10`), have a single 4-connected `1`-component, have all `0`-cells connected to the exterior border, and match all 56 clue counts. The checker implements an exact **CDCL SAT-Modulo-Planar-Connectivity** solver (1-UIP conflict learning, two-watched literals, VSIDS, Luby restarts, and eager in-search connectivity propagation + minimal-cut conflict clauses, plus blocking clauses to enumerate up to 6 distinct solutions). Verified 1,000/1,000 exact matches against an independent `2^(H*W)` brute-force enumerator on 3x3 and 4x4 grids, and solves 12x12 puzzles (including all-`1`s, unique-solution puzzles, and near-UNSAT puzzles) in `< 1 ms`.

---

## Problem 210 (`Military Exercise`)

- **Input parsing**: `1.in` splits fighter definitions across two lines (`x y` on one line, `G C` on the next) whereas the statement text describes `x y G C` on one line. The checker uses token-based input parsing so both formats are handled identically.
- **Simulation rules & ambiguities**:
  - **Movement**: At most one successful `move` per fighter per frame (a second `move` for the same fighter in the same frame is ignored; if an earlier `move` failed/was ignored, a later valid `move` in the same frame is allowed). Moving into an undestroyed red base or out of bounds or with `fuel < 1` is ignored; moving into an already-destroyed red base is allowed. Multiple fighters may occupy the same cell.
  - **Refueling / reloading**: `fuel <id> <count>` and `missile <id> <count>` require `count > 0` and the fighter currently on a blue base. Following "transfer ... (up to remaining base supply and tank/missile capacity)", the transferred amount is clamped to `min(count, base_supply, remaining_capacity)`. Multiple commands per frame are allowed.
  - **Attacking & `d = 0` red bases**: Official tests `2.in` and `3.in` contain red bases with `d = 0` and `v > 0`. All red bases start undestroyed (so an empty output earns `0` points, not free points from `d = 0` bases). `attack <id> <dir> <count>` requires `0 <= count <= fighter.missiles` and an adjacent undestroyed red base; it consumes `count` missiles and adds `count` to cumulative damage (overkill is allowed; `count = 0` is allowed and destroys a `d = 0` base when attacked from an adjacent cell; `count >= 1` also destroys a `d = 0` base). Multiple attacks per frame and attacking + moving in the same frame are allowed. Once `damage >= d`, the base is marked destroyed and `v` is added to `V` once.
  - **Malformed lines & frame limit**: Following the statement, malformed, unknown, or infeasible lines (including overly long lines > 255 bytes or lines with NUL bytes) are ignored without zeroing the score. Lines after the 15,000th `OK` are ignored; commands in the final frame before EOF execute even if the final `OK` is omitted. A 256 MB read safety cap prevents DoS from multi-gigabyte adversarial outputs.

---

## Problem 213 (`Sequence Shift (moqueve)`)

- **Bounds & validation**: Requires `1 <= x <= n` (even when `m = 0`), `0 <= m <= 230 * n`, and for each operation `1 <= l <= r <= n`, `r - l + 1 == x`, and `d in {0, 1}` (`0` = left cyclic shift by 1, `1` = right cyclic shift by 1). Verifies no trailing tokens and that the final array equals `[1, 2, ..., n]`.
- **Zero-cost exception**: A valid output with `m = 0` (when the input permutation is already sorted) earns `100` points after validation.

---

## Problem 225 (Set Merging)

- **Bounds & validation**: Requires `n <= cnt_E <= 2,200,000`, `cnt_E - n` merge pairs `(u, v)` with `1 <= u, v < id` and `g(S_u) < f(S_v)` (which also implies `S_u` and `S_v` are strictly disjoint), followed by `q` indices `k_1..k_q` in `[1, cnt_E]`, and no trailing tokens.
- **Set-equality verification within 256 MB**: Storing explicit 4096-bit bitsets for `2.2 * 10^6` sets would require ~1.1 GB, exceeding the 256 MB checker limit. Because every legal merge combines strictly disjoint sets (`g(S_u) < f(S_v)`), each set's `min`, `max`, `size`, XOR hashes, and additive hash compose in `O(1)`. The checker stores exact `f` (`min`), `g` (`max`), `size`, plus **192 bits** of runtime-seeded random Zobrist hashes (two 64-bit XOR hashes + one 64-bit additive hash mod `2^64`, seeded via `std::random_device` + `steady_clock`) in ~66 MB at maximum `cnt_E = 2.2 * 10^6`, verifying every query against prefix hashes and an exact sparse-table RMQ for `[l_i, r_i]`. False-negative probability is `0`; false-positive probability for an invalid output is `< 2^{-176}` even against an adversary who inspects the checker source.
