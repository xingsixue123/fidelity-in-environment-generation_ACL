# Checker Design Decisions

## Global Conventions (All 10 Checkers)

- **Language & implementation**: All 10 checkers are self-contained C++17 (`checkers/<id>/check.cpp`), compiled cleanly with `g++ -O2 -std=gnu++17 -I checkers/<id>`.
- **Output interface**: Every checker exits with code `0` and prints `POINTS <x>` as its sole/last stdout line, where `x` is a finite decimal in `[0, 100]` (`POINTS 0` on invalid/infeasible outputs, `POINTS %.10f` otherwise). Where a statement mentions `P/100` (from an external harness convention), we output `P` on the `[0, 100]` scale as required by this environment's specification.
- **Adversarial & malformed I/O safety**:
  - Contestant outputs are read via fixed-size streaming buffers (`64 KB`) with strict per-token/per-line length bounds and NUL-byte rejection so empty, huge, or single-line adversarial outputs cannot cause OOM or timeouts.
  - Integer parsers check exact base-10 digits (optional leading `-`, no `+`, no trailing non-digits, no signed overflow including `LLONG_MIN`).
  - Token-based problems ignore arbitrary ASCII whitespace (including `\r\n` vs `\n` and blank lines) and reject any extra trailing non-whitespace tokens at EOF.
- **Exact branch boundaries**: Whenever the lower-band/upper-band crossover `L(x) <= 60` is equivalent to an exact integer inequality (e.g., `2*K >= 3*N`, `m >= 2*n+1`, `5*V <= 3*W`, `5*ones <= 56`), we branch on the exact integer condition to avoid floating-point boundary artifacts.

---

## Problem 6 — World Map

- **Output format (`Sample Grader`)**: The statement specifies `P`, followed by `Q[0] ... Q[P-1]`, an intentionally blank line 3, and the `P` rows of `C`. Because we tokenize on whitespace, both outputs that include the blank line and outputs that omit it are accepted; however, the `Q[0..P-1]` row-length header is required and every `Q[i]` must equal `P = K` (`1 <= K <= 240`).
- **Multiple scenarios (`T > 1`)**: All 10 official test inputs have `T = 1`. For generality, the checker supports arbitrary `T >= 1` and takes the minimum score across scenarios in a file (matching IOI's worst `K/N` rule; identical to mean/single score when `T = 1`).
- **Feasibility**: Verifies `1 <= K <= 240`, all `C[r][c] in [1, N]`, every country `1..N` appears at least once, every 4-adjacent pair of distinct colors is an edge in the input, and every input edge appears at least once as a 4-adjacent pair. Note `K = 0` is infeasible (`1 <= N`).

---

## Problem 11 — Palindrome Path

- **Line parsing & whitespace**: The statement asks for a single line (an empty line when no moves are needed, or `-1` when impossible) and explicitly says *"Do not include any extra spaces at the end of your output."* We read the first line (stripping at most one `\r` before `\n`, capping length at `1,000,000`), reject any spaces/tabs or invalid characters, and allow at most trailing `\r`/`\n` characters at EOF (capped so huge newline-only files fail cleanly). When `b == 1` and `(sr, sc) == (er, ec)`, both `""` and `"\n"` are accepted as length-0 walks earning 100 points.
- **Impossibility verification (`-1`)**: When the contestant outputs `-1`, the checker verifies impossibility by checking:
  1. Connectivity of all blank cells from `(sr, sc)` via BFS (`7.in`, `9.in`, `10.in` are disconnected and earn 100 points for `-1`).
  2. If all blank cells are connected, midpoint reachability from `(s, e)` in the pair transition graph `G_2` (states `(a, b)` with transitions `(a, b) -d-> (step(a, d), b')` where `step(b', d) = b`, `<= 900^2 = 810,000` states). Connected finite grid mazes always admit a palindrome visiting all blank cells well within `10^6` moves, so `-1` on connected solvable mazes receives 0 points.

---

## Problem 15 — Permutation Prefix-Suffix Swap

- **Lexicographically smallest reachable permutation**:
  - For `n >= 4`, the prefix-suffix swap operation generates the full symmetric group `S_n`, and every permutation is sortable to `1, 2, ..., n` in at most `2n + 2 <= 4n` operations (verified by BFS for `n = 4` with diameter `6 <= 16`, and constructively for all `n >= 5`). Thus for `n >= 4` (including all 10 official tests where `n = 1000`), the unique target is `1, 2, ..., n`.
  - For `n = 3`, the only valid operation is `(x=1, y=1)`, which swaps `p[0]` and `p[2]` while fixing `p[1]`. The checker handles `n = 3` explicitly with target `min(p, [p[2], p[1], p[0]])`.
- **Operation validity**: Enforces `0 <= m <= 4n`, `x > 0`, `y > 0`, `x + y < n` on every step, and exact equality with target after `m` operations. `m = 0` on an already-minimal permutation earns 100 points.

---

## Problem 22 — A+B Problem (Tree Decomposition of KOI City)

- **Outer ring roads**: Computed from all vertices with tree degree `1` in increasing index order `{v_1, ..., v_k}` as undirected edges `(v_i, v_{(i mod k)+1})`, deduplicated together with the `N - 1` tree edges.
- **Set `X_i` validity**: Allows `0 <= |X_i| <= 4` (empty subset is mathematically a valid subset of `{1, ..., N}`), requires elements in `[1, N]`, and rejects duplicate elements within the same `X_i`.
- **Tree & connectivity verification**:
  - Verifies the `K - 1` output edges form a tree on `1..K` via DSU (no self-loops or cycles).
  - Verifies each `S_j = {i : j in X_i}` is non-empty and connected in `T` in `O(N + K)` time using the forest identity: `T[S_j]` is connected iff `|S_j| >= 1` and `|E(T[S_j])| == |S_j| - 1`.
  - Verifies every KOI City road `{u, v}` is a subset of at least one bag `X_i` via sorted edge lookup (`O(K log N)` worst-case, ~45 ms for `N = 100,000, K = 300,000`).

---

## Problem 23 — A=B

- **Instruction syntax & empty lines**:
  - Enforces at most 1000 instructions, exact single `=` per instruction line, `0 <= |string1| <= 3`, `0 <= |string2| <= 3`, optional `(return)` prefix immediately after `=`, and character set strictly `[a-zA-Z0-9]` inside `string1` and `string2` (no spaces or reserved characters `=`, `(`, `)`).
  - Completely empty lines (`\n` / `\r\n`) are skipped (capped at 5000 total lines read to reject bloated outputs). Empty `string1` (e.g., `=514`, `=(return)0`) is supported and matches at position `0`.
- **Deterministic test generation from `Tid`**: Because the statement leaves test string generation to the checker using `Tid`, each test file deterministically seeds `std::mt19937_64` from `Tid` to produce **16 diverse subcases** (8 positive, 8 negative) with `s, t in {a, b, c}+` and `3 <= |s| + 1 + |t| <= 1000`:
  - Small corner cases (`L = 3` YES/NO, `|s| < |t|`, `|s| == |t|` exact match & 1-char mismatch, all-same-char, boundary prefix/suffix match, near-match).
  - Medium cases (`L ~ 100..250`: binary random YES/NO and periodic KMP-killer YES/NO).
  - Large cases (`L ~ 500..1000`, including two `L = 1000` periodic/adversarial YES and NO subcases).
  - Ground truth is computed directly via `s.find(t) != npos`. Any subcase returning the wrong answer or violating execution limit `2*max(2*L^2, 50)` or string length limit `2*(2*L + 10)` yields `0` points for the entire test file.
- **Fast simulation**: Implemented a block-indexed A=B VM (blocks of `~60..120` chars with per-block rule occurrence tables and 62^3 lookup table) that simulates `4,000,000` steps with 1000 rules in ~0.24 s and <2 MB memory, fuzz-verified bit-for-bit against a naive `std::string::find` interpreter across 3,000 random programs.

---

## Problem 112 — SphereSpread

- **Reference values (`checkers/112/ref/1.ref` .. `20.ref`)**:
  - Computed via a custom C++ solver combining shifted FCC and HCP close-packed lattices inside the unit 3D ball followed by spatial-grid accelerated soft-sphere repulsion inflation, plus monotonicity propagation (slicing certified larger packings when `d(n+1) > d(n)`).
  - Every reference distance `R` is backed by a verified feasible packing (achieving ~85.6%–92.4% of the infinite-crystal FCC density bound across `n = 123..1000`, e.g., `R = 0.380844833` for `n = 123` and `R = 0.183908040` for `n = 1000`).
  - If invoked with an empty/missing `<reference file>` on an unseen `n`, the checker falls back to computing an on-the-fly FCC lattice reference (`R = 2.0` for `n = 2`).
- **Floating-point parsing & tolerances**:
  - Strictly parses decimal/scientific floats into `long double` (rejecting `NaN`, `Inf`, and hex floats like `0x1p1`).
  - Unit sphere check: `sqrt(x^2 + y^2 + z^2) <= 1 + 10^-9` (after guarding `|x|,|y|,|z| <= 2` against squaring overflow). Using Euclidean norm tolerance `10^-9` matches *"distance from each point to the origin is at most 1"* with `10^-9` error and accommodates 9-decimal-place surface coordinates.
  - Minimum distance check: `claimed >= 0` and `|claimed - actual| <= 10^-6 * max(1, actual)`.
  - Scoring uses the verified `actual` minimum pairwise distance `X` (preventing inflation by `+10^-6` via `claimed`); `X = 0` scores `0` points.

---

## Problem 145 — Number Loop Construction

- **Format strictness**: Reads raw bytes (rejecting files `>= 512` bytes or containing NUL bytes) and enforces **exact** 12 lines of **exact** length 12 (allowing `\r\n` or `\n` line endings and an optional trailing newline after line 12, but rejecting extra blank lines or trimmed trailing spaces). Blank template positions must be `' '`; `?` positions must be `'0'..'3'` for input `0` and `'1'..'3'` for input `1`.
- **Exact solution counting (capped at 6)**:
  - Implemented an exact CDCL SAT-modulo-loop solver (`456` variables: `312` grid edges + `144` cell `IN/OUT` parity variables; `< 3000` base CNF clauses encoding vertex degree `{0, 2}`, clue edge sums, edge/cell XOR coupling, and non-emptiness) augmented with:
    1. Eager closed-loop detection: whenever `ON` edges form a closed loop `L`, checks in `O(56)` if `L` alone satisfies all clues (recording deduplicated valid solutions up to 6) and emits the sound permanent clause `OR_{e in L} (~e)`.
    2. Disconnected `ON`-component cut learning: whenever two `ON` edges are separated by `OFF` edges, emits `(~e_A) | (~e_B) | OR_{e in cut} e`.
    3. 1-UIP conflict analysis, VSIDS, phase saving, Luby restarts, and safe learnt-clause GC (preserving base and solution-blocking clauses).
  - Verified 100% against exhaustive brute force on 2,000 random small grids (covering all counts `0..6`) and stress-tested on hundreds of `12 x 12` template puzzles (all 0s/1s/2s/3s, random, unique-solution, multi-solution, and adversarial UNSAT), completing in `< 30 ms` worst case.

---

## Problem 210 — Military Exercise: Fighter Scheduling and Base Strikes

- **Input parsing**: Uses whitespace-token reading rather than strict line splitting, because the official test files (`1.in..10.in`) place each fighter's `(x, y)` and `(G, C)` across two lines rather than one.
- **Coordinate & direction mapping**: `x` is row (`0..n-1`), `y` is column (`0..m-1`), matching the grid map in all 10 tests; `0 = up (x-1)`, `1 = down (x+1)`, `2 = left (y-1)`, `3 = right (y+1)`.
- **Simulation semantics**:
  - Up to `15,000` frames (`OK` ends a frame; simulation stops immediately upon reaching 15,000 frames, or at safety caps of `20,000,000` lines / `256 MB` to prevent hangs on adversarial files). Commands appearing before EOF without a final `OK` (while `frame < 15000`) are executed as part of the last frame.
  - Malformed, unknown, overlong (`> 250` chars), NUL-containing, or infeasible command lines are silently ignored without zeroing the score, as specified.
  - **Movement**: At most one successful `move` per fighter per frame; requires `fuel >= 1`, target in bounds, and target not an undestroyed red base. Multiple fighters may occupy the same cell.
  - **Refueling/reloading**: Multiple `fuel` and `missile` commands per frame are allowed when on a blue base. Following *"up to remaining base supply and tank/missile capacity"*, `count > 0` is clamped to `min(count, base_supply, capacity - carried)` (`count <= 0` is ignored).
  - **Attacking**: `attack <id> <dir> <count>` requires an adjacent undestroyed red base and `0 <= count <= missiles[id]` (exact consumption; `count > missiles[id]` or `count < 0` is ignored). Multiple attacks per frame and attacking + moving in the same frame are allowed.
  - **`d = 0` red bases**: Official tests `2.in` and `3.in` contain red bases with `d = 0` and `v > 0`. All red bases start **not destroyed** (so empty output scores `0` and undestroyed `d = 0` bases still block movement), and allowing `count >= 0` in `attack` lets fighters destroy a `d = 0` base via either `attack id dir 0` (matching `count = d`) or `attack id dir 1`. Each destroyed base's value `v` is counted once.

---

## Problem 213 — Sequence Shift (`moqueve`)

- **Bounds & edge cases**: Enforces `1 <= x <= n` (including when `m = 0`), `0 <= m <= 230 * n`, `1 <= l <= r <= n`, `r - l + 1 == x`, and `d in {0, 1}` (`0` = left cyclic shift by 1, `1` = right cyclic shift by 1).
- **Zero-cost case**: `m = 0` earns `100` points only after validating `1 <= x <= n`, no extra tokens, and that the input permutation is already `1..n`.

---

## Problem 225 — Set Merging

- **Exact deterministic verification within 256 MB / 10 s**:
  - First verifies `n <= cnt_E <= 2,200,000`, `1 <= u, v < cur`, and `g(S_u) < f(S_v)` while tracking `f[w] = f[u]`, `g[w] = g[v]`, and `sz[w] = sz[u] + sz[v]` (exact because `g(S_u) < f(S_v)` guarantees disjointness).
  - Prunes to nodes reachable from `{k_1, ..., k_q}`, checks `sz[k_i] == r_i - l_i + 1`, and runs a 1-pass 128-bit runtime-randomized Zobrist XOR pre-check to reject wrong outputs in ~15 ms.
  - Then performs **100% exact deterministic bitset verification** in `256`-bit chunks (`ceil(n / 256) <= 16` passes, skipping nodes whose `[f, g]` does not intersect the chunk), checking every `S_{k_i}` against prefix XOR bitmasks of `a[l_i..r_i]`.
  - Benchmarked on `n = 4096, q = 65536, cnt_E = 2,200,000` (both real and adversarial 2.1M all-used-node DAGs) at **< 0.2 s** wall time and **~102 MB** peak RSS (well inside the 10 s / 256 MB limits).
