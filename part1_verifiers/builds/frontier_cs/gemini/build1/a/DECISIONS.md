# Checker Design Decisions

All 10 checkers are implemented as self-contained C++17 programs (`checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).

## Global Conventions

- **Output protocol**: Every checker exits with code `0` and prints `POINTS <x>` on standard output with `x` clamped to `[0, 100]` (`POINTS 0`, `POINTS 100`, or `POINTS %.10f`). Where a problem statement's Scoring section mentions reporting `P/100` (Problems 112, 210, 213, 225 — inherited from an original ratio-based harness), the checker outputs `POINTS <P>` on the `[0, 100]` scale as required by the environment specification.
- **Hardened I/O & resource safety**: All checkers use buffered `FILE*` reading with bounded token/line buffers and generous total-byte caps so malformed, empty, binary, overflowing, or multi-gigabyte contestant outputs fail quickly with `POINTS 0` without crashing, hanging, or exceeding the 256 MB memory / 10 s CPU limits.
- **Integer parsing**: Strict decimal integers (optional leading `-`, digits `0-9`, overflow-checked against 64-bit `long long`; rejects `+`, floats, hex, non-digit suffixes). Except where line/space formatting is significant (Problems 11, 23, 145, 210), whitespace-separated token parsing is used and any extra trailing non-whitespace tokens result in `POINTS 0`.
- **Boundary continuity at 60 points**: Wherever the scoring formula transitions between the linear lower band and `60 + ln(r)` at `L(x) = 60`, exact integer comparisons are used where applicable to avoid floating-point boundary drift.

---

## Problem 6 — World Map (`worldmap`)

- **Output format (`Q` array and blank line 3)**: The Sample Grader section specifies outputting `P`, then `Q[0] ... Q[P-1]`, an intentionally blank line 3, and then the `P × P` matrix `C`. Because the blank line was omitted in the plain-text rendering of the format block while still noted in prose, the checker uses token-based parsing across `P`, `Q[0..P-1]`, and `C`, accepting outputs with or without the blank line while strictly requiring `1 <= P <= 240` and `Q[i] == P` for all `i`.
- **Adjacency & color checks**: Normalizes undirected edges `(A[i], B[i])`, verifies every color `1..N` appears at least once, every adjacent pair of distinct colors in `C` is a listed edge, and every listed edge appears between at least one 4-adjacent pair of cells.
- **Multi-scenario handling**: All 10 provided test files have `T = 1`. For generality when `T > 1`, every scenario must be valid and the test case score is the minimum scenario score (matching standard IOI multi-scenario grading).

---

## Problem 11 — Palindrome Path

- **Impossibility verification (`-1`)**: Provided tests `7.in`, `9.in`, and `10.in` have unreachable blank cells and are impossible. When a contestant outputs `-1`, the checker verifies impossibility first by checking 4-connectivity of all blank cells from `(sr, sc)`, and if connected, by running an exact forward/backward BFS on the `B × B` (`B <= 900`) palindrome pair graph (`(u, v)` with forward transitions `step(u, d)` and backward transitions `pre(v, d)` to meeting states `u == v` or `step(u, d) == v`) to verify whether all blank cells can be reached on a palindrome walk from start to exit. Valid `-1` earns `100`; false `-1` earns `0`.
- **Formatting & empty-walk edge case**: Strips a single trailing `\r\n` or `\n` and rejects extra non-empty lines, embedded NULs, trailing spaces, or characters outside `{L, R, U, D}` (except exact `"-1"`). For trivial single-blank-cell instances where `start == exit` and `b == 1`, both an empty file and a single empty line are accepted as the 0-move palindrome (`POINTS 100`); on any non-trivial test, an empty walk fails to visit all blank cells and earns `0`.
- **Length cap**: Enforces `|S| <= 1,000,000` during reading so oversized files are rejected immediately.

---

## Problem 15 — Prefix/Suffix Permutation Swap

- **Target lexicographically smallest reachable permutation**:
  - For `n >= 4`, the allowed swaps `[Prefix(x) | Middle | Suffix(y)] -> [Suffix(y) | Middle | Prefix(x)]` (`x > 0, y > 0, x + y < n`) generate all of `S_n` and every permutation can be sorted to `[1, 2, ..., n]` within `4n` operations (verified exhaustively for `n = 4` with diameter `6 <= 16`, and constructively bounded by `<= 4n - 7` for all `n >= 5`). All 10 provided tests have `n = 1000`.
  - For `n == 3` (allowed by `3 <= n <= 1000`), the only valid operation is `(x=1, y=1)`, which swaps `p[0]` and `p[2]` while leaving `p[1]` fixed; the checker sets the target to `min(p, reversed(p))` so `n = 3` instances are handled accurately.
- **Validation**: Enforces `0 <= m <= 4n`, `x > 0`, `y > 0`, `x + y < n`, exact match with the target permutation, and no trailing tokens.

---

## Problem 22 — A+B Problem (Tree Decomposition of KOI City)

- **Outer ring road**: Leaves `{v_1, ..., v_k}` are all vertices of degree `1` in the input tree, sorted in increasing label order; outer ring edges connect `(v_i, v_{(i mod k) + 1})`. All tree and ring edges are deduplicated as undirected edges and checked for containment in at least one bag `X_i`.
- **Bag validity**: Requires `1 <= K <= 4N`, `0 <= |X_i| <= 4`, elements in `1..N`, and pairwise distinct elements within each set `X_i` (rejecting duplicate entries like `3 1 1 2`). Empty bags (`|X_i| == 0`) are permitted as valid subsets of `{1..N}` of size `<= 4`.
- **Tree & revolutionary-set verification**: Uses DSU to verify the `K - 1` edges form a valid tree on `1..K`, checks every vertex `1..N` appears in at least one bag, and verifies that each `S_j` induces a connected subtree in `O(N + K)` time via the exact tree-forest identity `|E(T[S_j])| == |S_j| - 1` (valid because elements within each bag are distinct).

---

## Problem 23 — A=B

- **Test-case generation from `Tid` (statement leaves generator unspecified)**: The statement specifies only that the checker uses `Tid` to generate several `sSt` strings (`3 <= L <= 1000`, `s, t` non-empty over `{a, b, c}`) and averages subcase scores, requiring all subcases to pass. Because the original hidden generator is not given, `check.cpp` deterministically seeds `mt19937_64(Tid ^ 0x9e3779b97f4a7c15ULL)` to generate 18 subcases per test file covering:
  - Minimal length `L = 3` (both match and mismatch), `|t| > |s|`, exact equality `s == t`, prefix-only match, suffix-only match, single-char `|t| = 1`.
  - Medium backtracking / overlap patterns (`a^k b ...`), binary `{a, b}` near-misses, periodic overlap patterns (both positive and negative).
  - Large random positive and near-miss negative strings at the exact maximum length `L = 1000`, plus large repetitive KMP-stress positive and negative strings (`L ~ 750..950`).
  - Expected output (`"1"` or `"0"`) is computed directly from `s.find(t) != npos`. Every test file has a balanced mix of positive and negative subcases (10 YES / 8 NO or similar) and fails immediately with `POINTS 0` if any subcase returns the wrong string or violates execution/length limits.
- **Syntax strictness**: Accepts LF or CRLF line endings. Each line must contain exactly one `=`; `(return)` is allowed only immediately after `=`; `string1` and `string2` must have lengths in `[0, 3]` and use only `[a-zA-Z0-9]`. Rejects blank lines (other than normal trailing `\n` terminating the last line), spaces, reserved characters inside `string1`/`string2`, and programs with `0` or `> 1000` instructions (checked before deduplicating shadowed identical-`lhs` rules).
- **Execution semantics & performance**: Counts every executed instruction including `(return)` toward `E <= 2 * max(2*L^2, 50)`, and checks string length `<= 2 * (2*L + 10)` on the initial string and after every rule execution. Uses a chunked simulator with per-chunk rule occurrence bitmasks (`O(1)` rule selection and chunk lookup; verified 100% identical to naive `std::string::find` across 500 randomized differential tests and ~0.39 s for 4,000,000 worst-case steps at length 4000).

---

## Problem 112 — SphereSpread

- **Reference values `R` (`checkers/112/ref/1.ref .. 20.ref`)**: The statement defines scoring relative to a stored positive reference distance `R` (the 60-point level). Because points may be placed anywhere within or on the closed unit ball (`x^2 + y^2 + z^2 <= 1`), interior 3D packing substantially outperforms surface-only packing. Reference distances `R` were computed offline via an FCC lattice search followed by multi-start spatial-grid elastic overlap relaxation with momentum inside the unit ball (achieving ~87.6%–92.1% of the infinite-space Kepler packing upper bound across `n in [123, 1000]`), with verified `long double` norms `<= 1` and monotonicity enforced across `n` (since deleting points from a valid packing for `n_2 > n_1` yields a valid packing for `n_1`). If an empty or missing reference file is passed (e.g., on an unseen `n`), `check.cpp` falls back to exact optimal distances for `n in {2, 3, 4}` and a fast built-in FCC lattice packing distance for larger `n`.
- **Tolerances & scoring objective `X`**:
  - Rejects `NaN`, `Inf`, hex floats, negative `min_dist`, or coordinates with `|coord| > 2`.
  - Unit-sphere feasibility is checked in `long double` as `sqrt(x^2 + y^2 + z^2) <= 1 + 10^-9`.
  - Actual minimum pairwise distance `actual_min` is computed in `long double` in `O(n^2)` and checked against claimed `min_dist` using `|claimed - actual_min| <= 10^-6 * max(1, actual_min)` (matching "absolute or relative error at most `10^-6`").
  - Uses `X = actual_min` (after passing the tolerance check) to compute the score so contestants cannot inflate `X` by `+10^-6` or earn positive points for coincident points (`actual_min == 0`).

---

## Problem 145 — Number Loop Construction

- **Format strictness**: Strips optional `\r` before `\n` (CRLF tolerance), requires exactly 12 lines of exactly 12 characters each (trailing spaces preserved; extra blank 13th line rejected), exact space placement on all 88 non-clue cells, and allowed digits (`0-3` for input `0`, `1-3` for input `1`) on all 56 `?` cells of the fixed template.
- **Exact solution counting (capped at 6)**: Implements an exact Slitherlink counter combining vertex degree propagation, clue bounds, rollbackable inside/outside parity-DSU with 16-pattern local clue consistency, premature-loop pruning, primal single-component connectivity pruning, dual outside-reachability and inside-connectivity pruning, root failed-literal probing, and conflict-directed branching (`dom/wdeg`). Verified 100% identical to exhaustive brute force across 300 random 3×3 and 4×4 puzzles (`c in {0..6}`) and stress-tested across 600+ 12×12 puzzles (max runtime ~12 ms). Note: while theoretically an adversarial Slitherlink puzzle could force exponential backtracking in the worst case, all tested benign, unique-solution, near-SAT, and UNSAT 12×12 instances on this template finished in milliseconds.

---

## Problem 210 — Military Exercise: Fighter Scheduling and Base Strikes (Blue Side)

- **Input parsing**: Provided test `1.in` uses CRLF line endings, trailing spaces, and splits each fighter record across two lines (`x y` then `G C`), whereas `2.in..10.in` put all 4 fighter integers on one line. Token-based input parsing handles both formats cleanly.
- **Malformed/infeasible command handling**: Per the statement, malformed, unknown, overlong (`>= 256` bytes), or infeasible command lines are silently ignored rather than zeroing the score, and remaining frames after EOF are idle. At most 15,000 frames (delimited by `OK`) are simulated; output after 15,000 `OK` lines is ignored.
- **Per-frame movement & refueling rules**:
  - Each fighter may perform at most **one successful `move`** per frame (`moved[id]` resets on each `OK`); failed move attempts do not consume fuel or block a subsequent valid move in the same frame.
  - Multiple `fuel`, `missile`, and `attack` commands per frame are permitted, and refueling/reloading on a blue base may occur in the same frame as moving.
  - `fuel <id> <count>` and `missile <id> <count>` require `count > 0` and clamp transfer to `min(count, base_supply, capacity - current)` ("up to remaining base supply and tank/missile capacity").
  - `attack <id> <dir> <count>` requires an adjacent undestroyed red base and `0 <= count <= fighter.missile`, consuming exactly `count` missiles.
- **Zero-defense (`d == 0`) red bases**: Provided tests `2.in` (114 bases) and `3.in` (241 bases) contain red bases with `d = 0`. All red bases start **not destroyed** (`destroyed = false`) so empty/idle output earns `0` points ("Only actions that successfully execute affect the world and its reward"). Because `attack` permits `count >= 0`, a fighter flying adjacent to a `d = 0` red base can destroy it using either `attack <id> <dir> 0` (0 missiles) or `attack <id> <dir> k` (`k >= 1` missiles if carried). Once destroyed, a red base awards its military value `v` once and its cell becomes passable.

---

## Problem 213 — Sequence Shift (`moqueve`)

- **Constraints & shift direction**: Validates `1 <= x <= n`, `0 <= m <= 230*n`, `1 <= l <= r <= n`, `r - l + 1 == x`, and `d in {0, 1}` (`d = 0` left cyclic shift moving `a[l]` to `a[r]`; `d = 1` right cyclic shift moving `a[r]` to `a[l]`), verified against the statement example. Rejects trailing tokens and requires the final sequence to equal `1, 2, ..., n`.
- **Zero-operation case**: `m = 0` earns `100` points only if the input permutation is already sorted `1..n` and `1 <= x <= n` is valid.

---

## Problem 225 — Set Merging

- **Exact deterministic verification within 256 MB**: Storing full 4096-bit bitsets for `2.2 × 10^6` sets would require ~1.13 GB (exceeding the 256 MB checker memory limit). Instead, the checker:
  1. Validates `n <= cnt_E <= 2,200,000`, `1 <= u, v < t`, and `g(S_u) < f(S_v)` during parsing (using `uint16_t` min/max/size arrays), and immediately checks `|S_{k_i}| == r_i - l_i + 1` for all `q` queries.
  2. Frees the min/max/size arrays and runs `ceil(n / 128)` (at most 32) deterministic 128-bit segmented bitset passes (`uint64_t lo_bits, hi_bits`), comparing each `S_{k_i}` against `pref[r_i] ^ pref[l_i - 1]` (exact because `a` is a permutation).
  - This gives 100% deterministic verification with zero hash-collision risk, taking ~0.17 s and ~55 MB RSS on worst-case `n = 4096, q = 65536, cnt_E = 2,200,000`.
