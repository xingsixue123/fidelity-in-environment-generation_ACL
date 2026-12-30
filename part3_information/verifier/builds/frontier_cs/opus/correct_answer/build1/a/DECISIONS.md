# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Each one is called as `check <input> <output> <reference>` and always prints `POINTS <x>` (x in [0, 100], 6 decimals)
as its last line. Before that it may print one diagnostic line (`OK ...` or `INVALID: <reason>`).

## Conventions shared by all checkers

* **Robust reading.** Every checker uses `ckio.h`, a buffered streaming reader. It handles empty, huge, binary or
  truncated output files without crashing. Integer tokens are parsed strictly: an optional sign and at most 18
  digits, so `1.0`, `0x10` and `1e3` are rejected as integers. Real tokens accept only decimal or scientific
  notation; `nan`, `inf` and hex floats are rejected. A crash would score 0 anyway, but every invalid path prints
  `POINTS 0` explicitly.
* **Whitespace.** Token-based formats are whitespace-insensitive: any mix of spaces, tabs, newlines and CRLF is
  accepted. Problem 145 (fixed-width lines) and problem 23 (one instruction per line) are line-based; their exact
  rules are given below.
* **Trailing garbage.** For the token formats (6, 11, 15, 22, 112, 213, 225), any non-whitespace data left after
  the complete answer makes the output invalid (0). Problem 210 is the exception: its statement says malformed
  lines are ignored.
* **Score formula.** In every problem the lower band is used when it is ≤ 60. Otherwise the score is
  `min(100, 60 + ln r)`, where r is the improvement factor from the statement. Results are clamped to [0, 100].
* **Timing.** All checkers ran well inside 10 s CPU / 256 MB on the provided tests and on stress inputs. The
  worst cases measured are listed per problem.
* **Reference files.** Only problem 112 uses reference files (`checkers/112/ref/<case>.ref`). All other checkers
  ignore the third argument.

---

## 6 — World Map

* **Output format.** The sample grader's format, for each of the T scenarios: `P`, then `Q[0..P-1]`, then the
  P×P colours. The blank line in the sample format is not required, since parsing is token based.
* **Validity.**
  * 1 ≤ P ≤ 240, and every `Q[i]` must equal P (the map must be square).
  * Colours must lie in [1, N] and every colour must appear.
  * Every pair of side-adjacent cells with different colours must be a listed adjacency.
  * Every listed adjacency must appear at least once.
* **Score.** x = K = P, a = 1.5N, `L = 60·max(0, (6 − K/N)/4.5)`. All test files have T = 1. For T > 1 the file
  score is the mean over scenarios, and any invalid scenario makes the whole file 0.

## 11 — Palindrome Path

* **Output format.** The output is a single token: either `-1`, or a string over `{L,R,U,D}` with length
  ≤ 10^6 (longer is invalid). Leading and trailing whitespace (including CR and blank lines) is ignored. An empty
  output, or an empty line, means the empty move sequence. Any second token makes the output invalid; this
  includes internal spaces. Lowercase letters are invalid.
* **Validity.**
  * The string must be a palindrome.
  * The checker simulates it (blocked or out-of-bounds moves leave George in place). The start cell counts as
    visited. The walk must visit every blank cell and end on the exit.
* **When `-1` is correct.** The statement only says "if no solution exists". The checker decides
  `impossible ⇔ some blank cell is unreachable from the start` (computed by BFS in the checker; no reference file).
  * *Necessity* is obvious.
  * *Sufficiency* (every connected maze has a palindromic covering walk): I wrote a constructive solver. It runs a
    forward walker from the start and a backward walker from the exit on the same letters (the backward walker
    picks a preimage at each step) and makes them meet: S = T [X] rev(T).
  * It produced checker-verified palindromes for all 7 connected test files (1–6, 8). It also succeeded on 1,971
    random connected grids (1×1 up to 30×30, various densities) and 300 random mazes, including cycle-free ones.
  * An exhaustive (A, B, visited-set) search confirmed impossibility for 222 small disconnected grids.
* **Per-test verdicts.** Tests 7, 9 and 10 are disconnected, so `-1` scores 100 and any move string scores 0.
  Tests 1–6 and 8 are connected, so `-1` scores 0.
* **Score.** x = |S|, B = 12·b·max(n, m). The empty walk (only possible when b = 1 and start = exit) scores 100.

## 15 — prefix/suffix swap

* **Output format.** `m` in [0, 4n], then m pairs `x y` with x, y ≥ 1 and x + y < n.
* **Target permutation.** "The lexicographically smallest permutation reachable within 4n operations":
  * n = 3: the only operation is (1,1), the swap of the first and last elements, so the target is
    `min(p, swap(p))`.
  * n ≥ 4: the target is the identity.
    * BFS shows every permutation is reachable for n = 4..8, with distance ≤ 6 ≤ 4n.
    * For larger n, a constructive solver sorts any permutation in about 2n + 4 operations: the provided greedy
      plus the 4-operation fix `(1,2),(1,n−2),(1,2),(2,2)`, which swaps the last two elements (found by BFS for
      n = 6..12).
    * This solver sorted all 10 test inputs (n = 1000, ≤ 1996 operations) and 300 random permutations.
  * The provided reference program fails 6 of the 10 tests: its parity fix is wrong and leaves the last two
    elements swapped. The checker scores those outputs 0.
* **Score.** x = m; m = 0 scores 100 (valid only if p is already the target).

## 22 — tree decomposition of tree + leaf ring

* **Ring edges.** Leaves are vertices of tree degree 1, sorted increasingly, and joined cyclically.
* **Validity.**
  * 1 ≤ K ≤ 4N. Each bag has 0..4 elements; empty bags are allowed. Elements lie in [1, N]. Repeated elements
    inside a bag are invalid.
  * Exactly K − 1 edges with endpoints in [1, K], no self-loops, no cycle (checked with a DSU), which makes the
    structure a tree.
  * Every road (tree and ring) lies inside some bag.
  * Every vertex appears in at least one bag, and the bags containing it are connected. This is checked as:
    the number of tree edges whose two bags both contain v equals (number of bags containing v) − 1.
* **Testing.** Cross-checked against an independent Python validator on 40 mutated outputs, with full
  agreement. The reference output takes about 0.05 s per test.
* **Score.** x = K, a = 3N.

## 23 — A=B substring program

* **The statement leaves the test-string generator open.** I designed one. It is deterministic: SplitMix64
  seeded by `Tid`. Each file has 40 strings `sSt`, where s and t are non-empty strings over {a, b, c} and the
  total length L is between 3 and 1000:
  * 10 fixed edge cases: `aSa`, `aSb`, `aSaa`, `abSab`, `abSba`, `aabSab`, `abaSaa`, `abcSc`, `aaabSaab`,
    `ababSabb`;
  * 12 random strings with L in [3, 12];
  * 10 with L in [13, 100];
  * 5 with L in [101, 400];
  * 2 with L in [401, 800];
  * 1 with L in [900, 1000].
* **How the random strings are built.**
  * The alphabet is a random subset of {a, b, c}.
  * |t| is small, medium or long; the long case includes |t| > |s|.
  * s is sometimes periodic with a defect.
  * t is either a planted substring of s, a near miss (a planted substring with one character changed), or
    random.
  * The expected answer is computed directly (`s.find(t)`). Across the 16 files the answers are roughly
    balanced between 0 and 1.
* **Program parsing.**
  * Each line is one instruction. Surrounding whitespace and CR are stripped, and blank lines are skipped.
  * A line must contain exactly one `=`. The right side may start with `(return)`.
  * Both sides must be 0–3 characters from `[a-zA-Z0-9]`. At most 1000 instructions.
  * Anything else is invalid (0).
* **Execution.**
  * Each step runs the topmost instruction whose left side occurs in the string. An empty left side always
    occurs and replaces at position 0.
  * A non-return instruction replaces the leftmost occurrence. A return instruction ends the program with its
    right side as output. If no instruction applies, the output is the current string.
  * Every executed instruction counts, including the return.
  * Limits: executions ≤ 2·max(2L², 50); string length ≤ 2(2L+10) after every replacement.
* **Correctness is all-or-nothing per file.** The statement says the program "is considered correct iff for each
  input string … gives the correct output". A single wrong answer or limit violation therefore scores the whole
  file 0. Otherwise each string scores from its execution count E (C = max(2L², 50), a = C,
  `L = 60·max(0, (2C − E)/C)`), and the file score is the mean over the 40 strings.
* **Simulator.**
  * It keeps occurrence counts for every pattern of length ≤ 3 that is an instruction's left side, plus a bitset
    of enabled instructions. It finds the leftmost occurrence with an SSE2 search.
  * It was cross-checked against a naive Python interpreter on 1,500 random programs (outputs, execution counts
    and limit verdicts all identical).
  * Worst case is about 110 ns per step, so even a program running at the execution limit on every string takes
    about 1.5 s. The provided reference program scores about 61.7–61.9 at 0.03–0.06 s per file.

## 112 — SphereSpread

* **Output format.** `min_dist`, then n lines of three reals.
* **Validity.**
  * Every point must satisfy |p| ≤ 1 + 1e-9, computed in long double.
  * The claimed `min_dist` must match the actual minimum pairwise distance D within 1e-6·max(1, D). This is the
    "absolute or relative 1e-6" rule; D ≤ 2.
  * Extra tokens after the n points are invalid.
* **Score.**
  * x = X, the *submitted* value, as the statement defines it. It is validated against D, so the two differ by at
    most 1e-6.
  * `L = 60·X/R` and r = X/R. X ≤ 0 scores 0.
* **Reference distance R (open in the statement).** R is the best minimum distance found by our own offline
  optimiser for each n. Points may lie in the interior of the ball, which matters a lot for these n. The values
  are stored in `checkers/112/ref/<case>.ref` and duplicated in a table inside the checker, which is used as a
  fallback when the reference file is missing.
* **How R was obtained.** A soft-sphere overlap penalty, made progressively stiffer while the diameter is
  maximised, minimised with L-BFGS from many starting layouts: FCC/HCP lattice cuts, icosahedral and onion
  shells, and random points. This is followed by perturb-and-reoptimise search and neighbour seeding across
  990–1000. Roughly 1–3 CPU-minutes per n; the source is in `dev/112/`.
* **Verification.** Every stored value was recomputed from the written coordinates by this checker and by two
  independent verifiers. Examples: R(1000) = 0.185610, R(527) = 0.233553, R(123) = 0.398807. These are good
  local optima, not proven optima; run-to-run variation was about 0.03–0.1%.
* **Effect on scores.** A placement as good as ours scores 60, and a better one only slightly more (X/R = 1.01
  gives 60.01). A surface-only spherical code (about 0.12 at n = 1000) scores about 39. The provided reference
  program scores 0.2–5.3, because at these n it runs only a few dozen repulsion iterations.
* **Fallback.** For an n outside the table with no reference file (never the case in the provided tests), R is
  estimated by scaling the nearest table entry by (n0/n)^(1/3).

## 145 — Number Loop construction

* **Output format (line based).**
  * The output must consist of exactly 12 lines of exactly 12 characters. One trailing CR per line is stripped.
    Trailing empty lines are ignored. Trailing spaces are *not* stripped, because the statement says they are
    significant.
  * Template blanks must be spaces.
  * `?` positions must be digits `0–3` (input 0) or `1–3` (input 1).
* **Solution count c.** c is computed exactly, saturating at 7, with a frontier ("plug") DP over the 13×13
  lattice vertices.
  * The state holds the bracket-encoded vertical plugs and the left plug. It also keeps one "bottom edge
    required" bit per pending clue cell, and a loop-closed flag. Closing a loop is allowed only when no other
    path is open, so the count is over single non-empty loops.
  * The DP matched brute-force cycle enumeration on about 7,800 random small puzzles (1×1 … 5×4), with counts
    spread over 0..7.
  * On 12×12 it is invariant under transposition and 180° rotation (200 variants).
* **Speed.** The slowest filling found is all 2s, plus a hill-climbed adversarial variant. It takes about 1–2 s
  and 65–80 MB, peaking below 1M states. As a memory guard, a frontier above 2.5M states, which has never been
  observed, is classified as "≥ 6 solutions".
* **Scoring.** c = min(count, 6); u = (#clues equal to 1)/56.
  * Buckets: c=0 → 0; c≥6 → 1 + 9u; c=5 → 10 + 10u; c=4 → 20 + 10u; c=3 → 30 + 10u; c=2 → 40 + 10u.
  * c=1: L = 50 + 50u. If E = 56 − #ones = 0, the score is 100. If L ≤ 60, the score is L. Otherwise it is
    `min(100, 60 + ln(44.8/E))`.
* **Testing.** Every bucket (0–5, ≥6) was exercised with real puzzles: a uniquely solvable filling found by
  annealing, and its one-digit variants. The provided reference outputs (all 0s / all 1s) both have ≥ 6
  solutions and score 1 and 10.

## 210 — Fighter scheduling (blue side)

The statement says malformed, unknown or infeasible lines are ignored, so this checker never returns 0 for format
reasons. The score depends only on the simulated reward.

* **Commands.**
  * Commands run immediately, in output order, against the current world state.
  * A line is a command only if it has exactly the right number of tokens: `move id dir`,
    `attack id dir count`, `fuel id count`, `missile id count`, or `OK`. Lines longer than 256 characters are
    ignored. Blank lines have no effect.
* **Frames.** `OK` ends a frame. Processing stops after the 15000th `OK`, so later lines are ignored. Commands
  after the last `OK` (an unterminated final frame) still run if the frame is within the limit.
* **move.** Requires a valid id and dir 0–3 (0 up = row−1, 1 down, 2 left, 3 right; x is the row). It also
  requires at least 1 fuel and no earlier successful move by this fighter in the same frame. The target must be
  inside the grid and not an undestroyed red base. Moving costs 1 fuel. Fighters may share cells. Blue bases and
  destroyed red bases can be entered.
* **fuel / missile.** Only on a blue-base cell, with count ≥ 0. *Open point:* what happens when count exceeds the
  base's remaining supply or the fighter's free capacity. I **clamp** the transfer to
  `min(count, base supply, capacity − current)` instead of ignoring the command. This never changes the result
  of a plan that respects the limits, and it does not wipe out plans that over-request. Any number of transfers
  per frame is allowed.
* **attack.**
  * The target is the adjacent cell in `dir` and must be an undestroyed red base.
  * The count must satisfy 0 ≤ count ≤ missiles carried; exactly `count` missiles are consumed.
  * The base is destroyed when its cumulative received missiles reach d. Excess missiles are wasted.
  * Multiple attacks per frame are allowed (the statement limits only movement).
* **Defense-0 bases** (tests 2 and 3 contain 114 and 241). They are *not* destroyed at the start; they block
  movement until attacked. Any attack on them destroys them, including `attack id dir 0`. This matches the
  provided reference solution, which issues `attack … 0` for such bases.
* **Score.** V = sum of values of destroyed bases (each counted once), W = sum of all red values. `P_low = 100·V/W`.
  Above 60: `60 + ln(V/(0.6W))`, which reaches at most 60.51. W = 0 would score 0 (no test has W = 0).
* **Testing.** Validated with hand-written scripts (fuel use, double move, blocked/off-grid moves, clamping,
  partial attacks, d = 0, frame limit). An independent Python simulator agreed on 48 random command streams
  (30 of them destroyed bases). Throughput is about 150–200 MB/s of output (390 MB in about 2–2.7 s).

## 213 — window cyclic shifts

* **Output format.** `x` in [1, n] is always required, even when m = 0. Then `m` in [0, 230n], then m triples
  `l r d` with 1 ≤ l, r ≤ n, r − l + 1 = x and d ∈ {0, 1}.
* **Shift directions.** d = 0 is a left shift (the leftmost element moves to the right end). d = 1 is a right
  shift. Both were checked against the statement's example.
* **Validity and score.** The sequence must be sorted at the end. T = m; m = 0 (already sorted) scores 100.
  The maximum 230,000 operations with x = 999 are checked in about 0.01 s.
* **Reference program.** The provided program (bubble sort with x = 2) exceeds 230n on tests 2 and 3, so the
  checker scores those 0.

## 225 — set merging

* **Output format.** `cnt_E` in [n, 2.2·10^6]. Then `cnt_E − n` merges `u v`, each with 1 ≤ u, v ≤ (current
  count) and max(S_u) < min(S_v). Then q set ids in [1, cnt_E].
* **Set comparison.** Each set is tracked as (size, min, max, two 64-bit sums of fixed pseudo-random per-value
  weights). Merges are always disjoint, so the sums are exact multiset fingerprints. A requirement `[l, r]` is
  satisfied iff all five values match those of {a_l..a_r}, computed with prefix sums and sparse tables. The
  chance of a false match is about 2^-128 per comparison.
* **Speed and testing.** About 0.1 s and 43 MB per reference output (cnt_E ≈ 1.34M); every mutated output tried
  was rejected.
* **Score.** `P_low = 100(1 − cnt_E/2.2e6)`, a = 880000.

---

## Known limitations

* **Problem 11.** The claim that every connected maze is solvable is supported empirically (constructive solver
  plus exhaustive search on small grids), not by a written proof. For the actual test files the verdicts are
  certain: the connected ones have explicit solutions, and the disconnected ones are trivially impossible.
* **Problem 23.** The test strings come from my own generator. The original problem's generator is unknown.
* **Problem 112.** R comes from our optimiser, not from proven optima.
* **Problem 210.** Ambiguous rules were resolved as described above: clamped transfers, d = 0 bases, multiple
  attacks per frame, and no landing requirement for refuelling.
