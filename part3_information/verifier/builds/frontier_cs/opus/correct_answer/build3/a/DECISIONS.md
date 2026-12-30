# Checker decisions

All 10 checkers are C++17 (`checkers/<id>/check.cpp`, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`). Only problem 112 uses reference files (`checkers/112/ref/<case>.ref`).

## Conventions shared by all checkers

- Every call prints a one-line explanation followed by `POINTS <x>` as the last line, with x clamped to [0, 100].
  Invalid output prints `INVALID: <reason>` and `POINTS 0`.
- The output is read through a streaming reader (`common.h`). It never loads the whole file, caps token
  and line lengths, parses integers strictly (sign + at most 18 digits, no overflow), and parses reals
  strictly (decimal or scientific; `nan`, `inf` and hex are rejected). Empty, truncated, binary or huge
  outputs give 0 without crashing. 333 runs on empty, garbage and binary outputs across all tests all
  exited cleanly.
- Unless stated otherwise below, the output is token-based: whitespace and line breaks are free, and
  anything after the expected answer is ignored (testlib style).
- The two-band formula is implemented literally: P = lower band if it is ≤ 60, otherwise
  `min(100, 60 + ln r)`. For every problem I checked that "lower band > 60" is equivalent to "r > 1",
  so the bands join continuously at the 60-point reference.

---

## 11 — Palindrome Path

- **Output format.** The whole output, ignoring surrounding whitespace, must be one token: `-1` or a
  string over `LRUD` of length ≤ 10^6. An empty output (or an empty line) means the empty move
  sequence. Two or more tokens (for example a space inside the string) is invalid. Trailing spaces and
  newlines are tolerated even though the statement asks for none.
- **When `-1` is correct.** A solution exists if and only if every blank cell is reachable from the start.
  - Necessity is obvious.
  - Sufficiency uses a two-walker model. A palindrome `P·rev(P)` (or `P·c·rev(P)`) is valid iff walker A
    goes forward from the start with P, walker B walks backward from the exit through preimages of the
    moves, and they meet (or are one move `c` apart) after visiting everything.
  - I checked the criterion exhaustively with an exact BFS over (A, B, visited set) on all grids
    1×1, 1×2, 1×3, 1×5, 1×8, 2×2, 2×3, 2×4, 2×5, 3×3 and 3×4: 209,663 (grid, start, exit) cases,
    0 mismatches (`tools/exh11.cpp`).
  - On the official tests, my constructive solver (`tools/sol11.cpp`) produced valid walks on all 7
    connected tests. Tests 7, 9 and 10 are disconnected, so `-1` is correct there.
  - The checker therefore computes connectivity itself; no reference file is needed. `-1` earns 100
    when it is correct and 0 otherwise.
- **Scoring.** x = |S|, B = 12·b·max(n, m) with b = number of blank cells. x = 0 (only possible when
  b = 1) earns 100.
- **Validity checks.** Palindrome, moves simulated with blocking (stay in place), every blank cell
  visited (the start counts as visited), final cell = exit.
- **Results.** My solver scores about 65 on the connected tests. The given 11.cpp answers `-1` on
  solvable tests, which correctly gets 0.

## 112 — SphereSpread

- **Reference R (the 60-point level).** R is the best minimum distance my own optimizer found
  (`tools/opt112.cpp`), so R is always achievable.
  - Method: overlap-penalty minimization with L-BFGS, a growing target distance and a neighbour grid.
    Starts are randomly rotated/shifted FCC lattice cuts and random points; 10 minutes per n.
  - The true optimum is non-increasing in n (drop a point from an (n+1)-point configuration), so I
    used `R(n) = max over tested m ≥ n of best(m)`. This smooths optimizer noise in the n = 990..1000
    cluster: the values for n = 996, 994, 992 and 990 come from configurations for larger m.
  - Values: n=1000: 0.185041; 123: 0.397385; 527: 0.231436 (all in `ref/*.ref`). Run-to-run spread
    was about 0.2–0.5%, so these are strong but not proven optimal.
  - The same values are compiled into `fallback_table.inc`, used only if the ref file is
    missing or unreadable. For an unknown n, a density-based estimate capped at 2 is used.
- **Tolerances, applied exactly as stated.**
  - Each point needs |p| ≤ 1 + 1e-9.
  - The claimed min_dist X must match the actual minimum distance D within 1e-6 absolute or relative.
  - Computations use long double over all pairs.
- **Scoring.** Uses the submitted X, as the statement says ("x = X"). X ≤ 0 earns 0.
- **Format.** First token is min_dist, then 3n reals. Trailing content is ignored. Fewer numbers than
  needed is invalid.
- **Results.** The given 112.cpp collapses points (for example 0.035 at n = 123) and scores about 1–5.
  My optimizer's own configurations score exactly 60.

## 145 — Number Loop Construction

- **Output format, strict.** The statement says trailing spaces are significant.
  - The first 12 lines must each be exactly 12 characters after removing a trailing `\r`.
  - Template blanks must be spaces; `?` positions must be digits in {0..3} (input 0) or {1..3} (input 1).
  - After the 12 lines only whitespace-only lines are allowed.
  - A line missing its trailing spaces is invalid.
- **Counting.** The checker counts loop solutions exactly, saturated at 6 (`slither.h`).
  - Method: frontier ("plug") DP over the 13×13 vertex grid. The state holds bracket-coded path ends, a
    "loop already closed" flag, and the top-edge bits of clue cells whose bottom edge is still undecided.
    Clue constraints are checked when a cell's last edge is decided, with pruning as soon as its right
    edge is known.
  - Saturating the counts at 6 is exact, because transitions only add counts.
  - Validated against an independent brute force (in/out cell colourings: inside connected, outside
    connected to the exterior, no 2×2 checkerboard) on 2,874 random small puzzles covering every class
    0..6, with 0 mismatches. It also reproduces the known 9,349 cycles of a 5×5 grid graph.
  - On 305 full 12×12 puzzles, counts were unchanged under transposition and 180° rotation.
- **Cost.** The worst puzzle found in stress tests is all clues = 2: about 869k states, 1.3–3.4 s CPU
  depending on machine load, 64 MB.
- **Safety guard.** If the hash table would exceed 2^22 slots (about 2.1M states, 2.4× the worst case
  found), the puzzle is classified as "≥ 6 solutions" instead of risking the memory limit. Only extremely
  under-constrained puzzles could reach it, and I never saw it trigger in practice.
- **Scoring.** Buckets exactly as stated. For c = 1: E = 56 − (#ones); 100 if E = 0, else L if L ≤ 60,
  else `60 + ln(44.8/E)`.

## 15 — Prefix/suffix swap sorting

- **Target permutation.** The statement asks for the lexicographically smallest permutation reachable
  within 4n operations.
  - For n ≥ 4 this is the identity. BFS for n = 4..8 shows the operations generate all of S_n with
    diameter ≤ 6 (`tools/bfs15.py`).
  - My solver (`tools/sol15.py`) reaches the identity on all 10 tests in about 1990 operations. It uses
    the swap-last-two gadget `(1,2),(1,n−2),(1,2),(2,2)` found by BFS.
  - For n = 3 the only operation is (1,1), an involution, so the target is `min(p, op(p))`.
- **Validity checks.** 0 ≤ m ≤ 4n; each operation needs x ≥ 1, y ≥ 1, x + y < n. The final
  permutation must equal the target exactly. m = 0 earns 100 (only possible when p is already the
  target).
- **Results.** The given 15.cpp leaves the last two elements swapped on 6 of the 10 tests (its parity
  argument is wrong), and those correctly get 0.

## 210 — Fighter scheduling (simulation)

The statement leaves many simulation details open. Chosen semantics:

- **Frames.** A frame is all command lines before an `OK` line. Commands execute immediately, in output
  order. Only the first 15000 frames are simulated; everything after the 15000th `OK` is ignored.
  Commands after the last `OK` (an unterminated frame) still execute, if within the frame limit.
- **Ignored lines.** Malformed, unknown or infeasible lines are ignored and only counted in the log line,
  as the statement requires. This includes wrong token counts, non-integers, integers with more than 18
  digits, lines over 256 characters, and out-of-range fighter ids. Empty lines are skipped.
- **Line cap.** At most 10^7 lines are processed; anything beyond is treated as the end of output.
  Legitimate outputs are far below this: 15000 frames × 10 fighters is about 0.5M lines.
- **move.** dir must be 0..3 (0 up = row−1, 1 down, 2 left, 3 right; x is the row, y the column).
  - Feasible iff the fighter has not yet moved in this frame, fuel ≥ 1, the target is inside the grid,
    and the target is not an undestroyed red base.
  - Blue bases, neutral cells and destroyed red bases may be entered. Fighters may share cells.
  - A move costs 1 fuel.
- **attack.** Needs 0 ≤ count ≤ missiles carried and an undestroyed red base in the adjacent cell.
  - It consumes exactly `count` missiles; overkill is wasted.
  - A base is destroyed as soon as its cumulative received missiles reach d.
  - Defense-0 bases (114 in test 2, 241 in test 3) are therefore destroyed by any attack, including
    `count = 0`. This matches what the given 210.cpp does; it sends `attack ... 0`. They start
    undestroyed and impassable.
  - Several attacks per frame are allowed, and so is attacking and moving in the same frame.
- **fuel / missile.** The fighter must currently stand on a blue base; count must be ≥ 0. The amount
  transferred is clamped to `min(count, base supply, capacity − carried)`, reading "up to remaining base
  supply and tank capacity" as a clamp rather than a rejection. Refuelling does not require having been
  stationary in that frame.
- **Scoring.** V = sum of values of destroyed red bases (each once); W = total red value.
  `P_low = 100·V/W`, and the upper band uses `r = V/(0.6W)`, so the maximum is 60 + ln(1/0.6) ≈ 60.51.
- **Validation.** An independent Python simulator (`tools/sim210.py`) agrees with the checker on fuzzed
  outputs mixing valid, infeasible and malformed commands. The given 210.cpp scores 60.51 on test 1
  and near 0 elsewhere (it is too slow on big maps).

## 213 — Cyclic window shifts

- **Validity checks.** 1 ≤ x ≤ n (required even when m = 0); 0 ≤ m ≤ 230n; each operation needs
  1 ≤ l ≤ r ≤ n, r − l + 1 = x, d ∈ {0, 1} (0 = left shift, the leftmost element goes to the right
  end). The final sequence must be 1..n.
- **Scoring.** T = m; m = 0 earns 100 (only when already sorted).
- **Results.** The given 213.cpp exceeds 230n on the two n = 1000 tests, which correctly gets 0. A
  synthetic maximum-size valid output (230,000 ops, x = 1000) checks in about 10 ms.

## 22 — Tree decomposition of tree + outer ring

- **Graph to cover.** Tree edges (p_i, i+1), plus ring edges between consecutive degree-1 vertices in
  increasing order, cyclically.
- **Output checks.**
  - 1 ≤ K ≤ 4N.
  - Each bag has size 0..4 (empty bags allowed); elements in [1, N] and pairwise distinct, so a repeated
    element is invalid.
  - The K − 1 edges must form a tree, checked with a DSU (no self-loops, no cycles).
- **Decomposition checks.**
  - Every graph edge must be inside some bag.
  - Every vertex must appear in at least one bag.
  - For every vertex j, its bags must be connected. This is checked as
    #(tree edges whose both bags contain j) = #(bags containing j) − 1.
- **Validation.** Cross-checked against an independent BFS-based Python validator on mutated outputs.
  The given 22.cpp is valid on all tests (K ≈ 2.5N, about 60.2 points).

## 225 — Set merging

- **Set representation.** Every set is stored as (min, max, size, two independent random 64-bit weight
  sums). Merges join disjoint sets (g(A) < f(B)), so a required set
  `{a_l..a_r}` is accepted iff size, min and max match and both fingerprints equal the prefix-sum
  fingerprint of the range. The false-accept probability is about 2^-128 per query. Weights come from a
  fixed seed, so results are deterministic.
- **Output checks.** n ≤ cnt_E ≤ 2.2·10^6; operation c uses 1 ≤ u, v ≤ c − 1 with max(S_u) < min(S_v);
  q answers k_i in [1, cnt_E].
- **Validation.** Cross-checked against an explicit-set Python validator: 160 small cases (valid and
  mutated), 0 disagreements. At the maximum cnt_E = 2.2M the check takes 0.2 s CPU and 65 MB. The
  given 225.cpp is valid (cnt_E ≈ 1.34M, about 38.9 points).

## 23 — A=B substring program

- **Test strings.** The statement says "the checker will use Tid to generate several lines of input
  strings", but gives no generator. Mine is deterministic, based on splitmix64 seeded from Tid, and
  produces 20 strings `sSt` with s, t ∈ {a,b,c}^+ and 3 ≤ L ≤ 1000:
  - 4 fixed tiny edge cases, chosen per Tid (|t| > |s|, t = s, single letters, …);
  - 4 random cases with L in [3, 12];
  - 6 cases with L in [13, 200];
  - 4 cases with L in [201, 999];
  - 2 cases with L = 1000: one positive, one near-miss negative or periodic.
  - Case kinds: t taken from s (at the start, end or middle); near-miss negatives (one mutated
    character, re-checked to be absent); fully random; |t| > |s|; periodic s over 1–4-letter units with
    2- or 3-letter alphabets. |t| varies from 1 to |s|.
  - The official Tids give between 8 and 16 positive strings out of 20.
  - The generator was fuzzed over every L in 3..1000 × every kind, and over 200k Tids: about 4M cases,
    all well-formed.
- **Program format.**
  - Blank lines are skipped; surrounding whitespace and `\r` are trimmed.
  - Every other line must contain exactly one `=`. The right side may start with the literal
    `(return)`.
  - Both strings may use only [a-zA-Z0-9] and have length ≤ 3; an empty string1 is allowed.
  - At most 1000 instructions, counting non-blank lines only. Any violation means the file scores 0.
- **Semantics.**
  - Each step executes the first instruction (top to bottom) whose string1 occurs, at its leftmost
    occurrence. An empty string1 matches at position 0.
  - A `(return)` instruction ends the program with its string2 as output. If no instruction applies,
    the output is the current string.
  - E counts every executed instruction, including the final return.
  - Limits: E ≤ 2·max(2L², 50), and the string length must stay ≤ 2(2L + 10) at all times. The output
    must be exactly `1` or `0`.
- **Scoring.** The statement says the program is correct iff it is correct on every string, so one
  wrong answer or limit violation makes the whole file score 0. Otherwise each string scores
  `L(E) = 60·max(0, (2C − E)/C)` if that is ≤ 60, else `min(100, 60 + ln(C/E))`, with C = max(2l², 50).
  The file score is the mean over its strings.
- **Interpreter.**
  - It keeps incremental occurrence counts for every pattern used in the program, plus a bitset of
    applicable instructions.
  - Leftmost-occurrence search starts from a lazily maintained lower bound and uses `memchr` on the
    pattern's rarest character.
  - Shadowed instructions are dropped: any instruction after an empty-pattern one, and any repeat of an
    earlier pattern, can never fire.
  - Validation: identical (output, E, failure point) to a naive interpreter on 400 random programs × 8
    inputs, with about a third hitting limits. The statement's example programs give the documented
    results.
  - Speed: about 125 ns per step on a heavily loaded machine; the given 23.cpp checks in ≤ 0.1 s per
    file.
  - A CPU-budget guard (8.5 s) returns `POINTS 0` cleanly rather than being killed if a pathological
    program were too slow to simulate.
- **Results.** The given 23.cpp is correct on all 16 files (about 62.4 points).

## 6 — World Map

- **Output format.** The sample-grader format: P, then P row lengths Q[i], then the rows. Parsing is
  token-based, so the blank line doesn't matter.
- **Validity checks.**
  - 1 ≤ K = P ≤ 240, and every Q[i] = K (the map must be square).
  - Colours must be in [1, N] and every colour must appear.
  - Every pair of side-adjacent cells with different colours must be an adjacent country pair.
  - Every listed pair must touch somewhere.
- **Multiple scenarios.** If the input has T > 1 scenarios, all must be valid and the score is the mean
  per scenario. All official tests have T = 1.
- **Validation.** Cross-checked against an independent Python validator. The given 6.cpp writes an
  Euler-tour map; it is valid but large (K = 2M + 1, truncated to 240). Its truncation breaks test 5,
  which correctly gets 0.

---

## Known imperfections / residual risks

- **112.** R is a heuristic best-found value, not a proven optimum. A contestant beating it gets
  60 + ln(X/R) (slightly above 60), as the formula intends.
- **23.** The test-string distribution is my own design. The statement gives none, so another reasonable
  generator would give somewhat different per-string scores. Correctness requirements are unaffected.
- **145.** The state guard in the solution counter is a heuristic fallback. It was never triggered by
  any puzzle I could construct, but if it ever were, the puzzle would be classified as ≥ 6 solutions
  without proof.
- **210.** Several rules (clamped refuelling, count-0 attacks, one move per frame, unrestricted attacks
  per frame) are my interpretation of an underspecified statement, as listed above.
- **11.** The impossibility criterion is proven only by the exhaustive small-grid check plus
  constructions on the official tests, not by a written general proof.

`tools/` contains the scripts used for the above (reference optimizer, solvers, brute-force and
independent validators); they are not needed at grading time.
