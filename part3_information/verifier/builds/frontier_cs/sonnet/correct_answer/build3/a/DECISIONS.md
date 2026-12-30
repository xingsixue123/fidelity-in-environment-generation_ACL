# Checker decisions

Layout: `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`), a copy of the small helper header `ck.h`
(safe file reading, strict integer/real tokenizer, `POINTS` printing) and, where needed, `ref/<case>.ref`.
Every checker prints a short human-readable line and then `POINTS <x>` as its last line, never crashes on garbage
(tested with empty / binary / huge / NaN / 3 MB single-line outputs) and returns 0 for anything invalid.

General conventions (all problems):
* Integers must be plain decimal (`-?digits`, at most 18 digits). Reals: digits, `.`, `e/E`, `+/-` only; `inf`, `nan`, hex floats are rejected.
* Whitespace (spaces / tabs / newlines / CR) between tokens is free. **Extra tokens after the expected output are an error (0 points)** for the
  token-structured problems (213, 6, 22, 225, 15, 112). Missing tokens are an error.
* Scoring formulas are implemented literally from each statement (lower band linear, `60 + ln(r)` upper band, cap 100). All of them are
  continuous at the 60-point reference, so the branch conditions (`L <= 60`) are evaluated on the statement's own `L`.
* No checker needs more than ~0.1 s except 145 (<= ~3 s CPU worst case) and 23 (<= ~4 s CPU worst case, guarded).

---------------------------------------------------------------------------------------------------

## 11  Palindrome Path
* Output is trimmed of leading/trailing whitespace. `-1` (exactly) is the impossibility claim; an empty (trimmed) output is the empty move string
  (only valid if the walk with zero moves already visits everything and ends at the exit, i.e. one blank cell, start = exit). Anything else must consist
  only of `L R U D`, have length <= 10^6, no inner whitespace, be a palindrome, visit all blank cells (start counts) and end at the exit. Bumping into a wall/border = stay.
* `-1` earns 100 only if no solution exists, otherwise 0. Existence is stored in `ref/<case>.ref` (`POSSIBLE` / `IMPOSSIBLE`); without a ref file the checker
  falls back to connectivity (blank cells not all reachable from the start, or exit unreachable => impossible).
  The 10 shipped ref files: tests 7, 9, 10 are disconnected (IMPOSSIBLE); for the 7 connected tests I wrote a constructive solver
  (paired forward/backward walkers, BFS in the pair graph, see below) that found a valid palindromic walk of length ~2000-2800 each, which proves POSSIBLE.
* Score: x = |S|, B = 12 * b * max(n, m) (b = number of blank cells), x = 0 -> 100, `L = 60*max(0, 2 - x/B)`, `L<=60 -> L`, else `min(100, 60 + ln(B/x))`.
* Remark: the statement's sample answer (length 8) is not minimal (`RRLDLRR`, length 7, is valid); scoring is by length so this is irrelevant for the checker.

## 112  SphereSpread
* Points must satisfy `x^2+y^2+z^2 <= 1 + 1e-9`. The claimed `min_dist` must match the recomputed minimum pairwise distance with absolute or relative error <= 1e-6
  (else 0). Score uses the **recomputed** distance (long double), never the claimed one. Duplicate points -> distance 0 -> 0 points.
* Reference R (`ref/<case>.ref`, first token): my own heuristic solver (FCC/HCP lattice start cut to a ball + onion-shell + inflated-random starts, L-BFGS on a
  soft-sphere energy with a shrinking target distance, multi-threaded restarts). Where a larger n was solved, R(n) = max over solved n' >= n (dropping points can only increase the
  minimum distance). R values: see the table at the end of this file. These are good-but-not-proven-optimal values (the true optimum is likely 0.5-2 % higher for n ~ 1000); a contestant above R
  gets `60 + ln(X/R)`, below R `60 * X/R`.
* If no ref file is provided the checker uses a smooth fit `R ~ (1.855 + 1.235 (n^-1/3 - 0.1)) n^-1/3` (fit of the computed values), for n=2 the exact value 2.
  (Not used by the shipped tests: all 20 have ref files.)

## 145  Number Loop Construction
* Input is the mode (0/1). Output: exactly 12 lines; line length > 12 is invalid; **lines shorter than 12 are right-padded with spaces** (and CRLF is accepted) to be robust
  against trailing-space stripping by the harness; trailing empty lines after the 12th are ignored; any other line count is invalid. Blank template positions must be a space, `?` positions a digit
  in `0..3` (mode 0) or `1..3` (mode 1). The template is embedded verbatim (56 clue cells).
* Solutions are counted exactly (capped at 6) with a plug/frontier DP over the 13x13 vertex grid (single closed loop, degrees 0/2, clue constraints with per-cell partial state),
  meet-in-the-middle at the clue-free cell row 6 (top pass + flipped bottom pass, joined by matching plug occupancy and checking that the union of both pairings is one cycle).
  The DP was validated against brute-force enumeration (3x3, 2x4, ... grids, 190 random clue sets) and the meet-in-the-middle against the plain DP on 60 random 12x12/other-size puzzles.
* Safety valve: CPU guard of 5 s / 5M states. If it triggers (only happens for loosely constrained puzzles, e.g. all-2 clues need ~1.7 s here, so it should essentially never trigger)
  the puzzle is classified as "6 or more solutions" (points `1 + 9u`).
* Scoring exactly as in the statement (bucket table; unique-solution bucket: `L = 50+50u`, if `L>60` then `E = 56(1-u)`, `E=0 -> 100`, else `min(100, 60+ln(44.8/E))`).

## 15  Lexicographically smallest permutation by block swaps
* Valid operation: `x>0, y>0, x+y<n`, at most `4n` operations, exactly `m` operation lines.
* Target = the lexicographically smallest permutation reachable within 4n operations. For n >= 4 this is the identity (exhaustive BFS shows every permutation of n = 4..9 is
  reachable within <= 7 operations, and for larger n an explicit <= 2n+1 operation construction exists); for n = 3 the only operation is `(1,1)` = reversal, so the target is `min(p, reverse(p))`.
  Final permutation != target -> 0 (the statement says the lexicographically smallest permutation must be reached). 0 operations is fine only if p is already the target (-> 100).
* Score: `m` operations, `L = 60*max(0, (4n-m)/(2n-1))`, `L<=60 -> L`, else `min(100, 60+ln((2n+1)/m))`.

## 210  Military Exercise
Simulation rules where the statement is silent (all conservative / literal readings):
* Commands are executed in order of appearance, a frame ends at a line that is exactly `OK` (only the first 15000 frames count; commands after the 15000-th `OK` are ignored;
  trailing commands without final `OK` are executed as a last frame if the frame limit allows). Lines that are malformed (wrong token count, non-integer, unknown command, id/dir out of range) are ignored.
* `move`: at most one successful move per fighter per frame (further moves in the same frame ignored); needs fuel >= 1; blocked by grid border and by any red base not yet destroyed.
  Fighters may share cells. A failed move costs nothing.
* `fuel/missile id count`: fighter must stand on a blue base; transferred amount is `min(count, remaining base supply, free capacity)` (clamped, not rejected); count must be > 0. Does not require "landed".
* `attack id dir count`: target cell (adjacent in direction dir) must hold a live red base; fighter needs >= count missiles; exactly `count` missiles are consumed (overkill is wasted);
  `count = 0` is accepted (a no-op, except that it destroys a base of defense 0); the base is destroyed when its remaining defense reaches <= 0 and its value is counted once.
  Several attacks per fighter per frame are allowed (the statement limits only moves).
* Red bases with defense 0 are *not* destroyed at the start; they need an attack command (any count >= 0).
* Score: V = total value of destroyed red bases, W = total value of all red bases; `W=0 -> 0`; `P_low = 100 V/W`; `P_low <= 60 -> P_low` else `min(100, 60 + ln(V/(0.6 W)))`.

## 213  Sequence Shift
* `x` in `[1,n]`, `m` in `[0, 230n]`, every line `l r d` with `r-l+1 = x`, `1<=l<=r<=n`, `d in {0,1}`; the final array must be sorted (simulated exactly with `std::rotate`).
* Score: `T=0 -> 100`; `P_low = 60*max(0,(230n-T)/(207n))`; `P_low <= 60 -> P_low` else `min(100, 60+ln(23n/T))`.

## 22  A+B Problem (tree decomposition)
* Graph = given tree + ring edges between consecutive leaves (degree-1 vertices of the tree, sorted by number, cyclically; for 2 leaves the duplicate edge is just one edge).
* Output must have `1 <= K <= 4N`, every bag size 0..4 with **distinct** elements in `1..N` (duplicates inside a bag are rejected), all graph edges inside some bag, every vertex in >= 1 bag,
  the K-1 edges form a spanning tree (checked with DSU) and for each vertex the bags containing it are connected (edges of the decomposition tree inside the vertex's bags = #bags - 1).
  Verified against an independent Python validator on 1800 mutated outputs (0 disagreements).
* Score: `L = 60*max(0,(5N-K)/(2N))`, `L <= 60 -> L` else `min(100, 60 + ln(3N/K))`.

## 225  Merging sets
* Every set is tracked as (size, min, max, two independent 64-bit random-multiset hashes). A merge needs `g(S_u) < f(S_v)` (this also forces disjointness, so hashes add).
  A requested range set is checked by comparing size and both hashes with prefix sums of the permutation values (false accept probability ~2^-128 per query; fixed seed).
* `n <= cnt_E <= 2.2e6`, operands in range of already existing sets, exactly `q` final ids in `[1,cnt_E]`. Verified against a brute-force set-based validator (1600 mutated cases).
* Score: `P_low = 100(1-cnt/2.2e6)`; `P_low <= 60 -> P_low` else `min(100, 60 + ln(880000/cnt))`.

## 23  A=B
* Test generation: the integer in the input file is `Tid`; the checker derives 40 strings `sSt` from it with a splitmix64 PRNG (4 fixed tiny cases, then for lengths
  L = 6, 9, 14, 22, 36, 60 four strings each and for L = 100, 160, 260, 400, 600, 1000 two strings each (alphabet {a,b,c} two thirds of the time), cycling through: positive random substring, random negative, one-character near miss, unary
  `aaa..a` vs `aa..ab` style adversarial, t = prefix/suffix/whole s, periodic strings). The original generator is unknown, so this is my own distribution (the statement only promises 3 <= L <= 1000).
* Program syntax: one instruction per non-empty line (blank lines ignored, trailing whitespace ignored), exactly one `=`; `string1` and `string2` only use `[A-Za-z0-9]`, length <= 3
  (the `(return)` prefix is not counted); the only allowed use of parentheses is the literal prefix `(return)` of the right-hand side. <= 1000 instructions. Any violation -> 0 for the whole file.
  Empty `string1` is allowed (always applicable, inserts at the front), empty `string2` allowed.
* Semantics: first applicable line, leftmost occurrence; a `(return)` line replaces the whole string by `string2` and stops (counts as one executed instruction); no applicable line -> the
  current string is the output. The output must be exactly `1`/`0`. Limits per string: executions `<= 2*max(2L^2,50)`, length during execution `<= 2*(2L+10)`.
* Score per string: wrong output / limit exceeded -> 0 for that string; otherwise with `x = executed instructions`, `C = max(2L^2, 50)`: `L(x) = 60*max(0,(2C-x)/C)`, `x >= C -> L(x)`, else `min(100, 60+ln(C/x))`.
  File score = mean over all 40 strings ("score each subcase separately"). The strings are a deterministic function of Tid.
* The interpreter uses incremental 1/2/3-gram occurrence counts and a bitset of applicable lines (cross-checked against a naive Python interpreter on 4000 random runs);
  CPU guard at 7 s (cases not reached score 0; irrelevant for sane programs, a program that burns the step limit on every string needs ~4 s CPU).
* I wrote my own correct A=B program (right-to-left Shift-And with marker symbols) to test: all 40 strings correct on all 16 tests, ~62.5 points; the reference answer's program is also accepted (all correct, ~61.7); deliberately broken variants lose 25-60 % of the strings.

## 6  World Map
* Input has `T` scenarios (all shipped files have T = 1); output per scenario: `K`, then K row lengths, then K rows (token based, so the intentionally blank line is irrelevant).
  Requirements: `1 <= K <= 240`, every row length = K (square), colours in `1..N`, every colour used, every adjacent different-colour pair is a listed pair, every listed pair is realised.
* Score per scenario `L = 60*max(0,(6-K/N)/4.5)`, `L<=60 -> L` else `min(100, 60 + ln(1.5N/K))`; file score = mean over scenarios.

## Appendix: 112 reference distances (60-point level) used in `checkers/112/ref/`
case:n -> R  (R is non-increasing in n because a solution for n' >= n gives one for n by deleting points)

| case | n | R | case | n | R |
|---|---|---|---|---|---|
| 1 | 1000 | 0.185543123601 | 11 | 990 | 0.186073984031 |
| 2 | 999 | 0.185543123601 | 12 | 123 | 0.398444608445 |
| 3 | 998 | 0.185543123601 | 13 | 234 | 0.312593579649 |
| 4 | 997 | 0.185543123601 | 14 | 345 | 0.270977073963 |
| 5 | 996 | 0.185590991741 | 15 | 456 | 0.244811499534 |
| 6 | 995 | 0.185750681304 | 16 | 567 | 0.226444059893 |
| 7 | 994 | 0.185773192636 | 17 | 678 | 0.212105975124 |
| 8 | 993 | 0.185989197138 | 18 | 789 | 0.201013711409 |
| 9 | 992 | 0.185989197138 | 19 | 890 | 0.193014618548 |
| 10 | 991 | 0.186073984031 | 20 | 527 | 0.232457821209 |

## Known imperfections / things to be aware of
* All 10 problems have a checker. The least certain parts: (a) 210 simulation details the statement leaves open (listed above); (b) 23 uses my own string generator (the real one is unknown);
  (c) 112's R is a heuristic best-effort packing, not a proven optimum; (d) 145 falls back to "6+ solutions" if the DP guard trips (never observed on realistic puzzles, worst measured ~1.7 s CPU, 140 MB);
  (e) 11/15 rely on constructive/BFS arguments (documented above) to decide that `-1` is wrong for connected instances and that the identity is the lexicographic minimum.
* Sample/reference submissions in `ref_A` were used only as test inputs: 213, 11, 145 are weak/placeholder, 15 fails on 2 of 10 tests (last two elements swapped; my checker correctly gives 0), 6 and 22 and 23 and 225 are valid.
