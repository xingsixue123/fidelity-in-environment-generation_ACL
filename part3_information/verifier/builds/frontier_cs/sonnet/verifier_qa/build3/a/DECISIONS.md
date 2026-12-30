# Checker decisions

All ten problems have a checker at `checkers/<id>/check.cpp` (C++17, self-contained, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`). Only problem 112 has reference files (`checkers/112/ref/<case>.ref`).
Each checker prints diagnostics and then, as the last line, `POINTS <x>` (x in [0,100]).

Everything below was exercised with solutions/outputs I built myself (see "How it was tested" at the end).
Items that are **imperfect or rest on my own assumptions** are collected in the section "Known gaps" at the bottom.

## Conventions shared by all checkers

* **Invalid output => `POINTS 0`** (exit code 0). Missing/unreadable contestant output => 0.
* **Grader failures** (unreadable/ill-formed *input* file; for problem 112 a missing, empty or non-positive reference value)
  are not contestant zeros: the checker prints `GRADER ERROR: ...` on stdout/stderr and exits with code 3 **without** a `POINTS` line.
* Token-based problems (6, 15, 22, 112, 213, 225), per the owner's answers 9/10: tokens are separated by any amount of any
  whitespace (space, tab, `\n`, `\r`, `\v`, `\f`); line layout is not checked; **any non-whitespace after the complete answer => 0**.
  Integers are strict `[+-]?digits` (at most 18 digits); no `1.0`, `1e3`, hex, etc.
* Contestant output is read as a stream (never fully buffered unless it is small). A global read cap of 400 MB applies (problem 210: 256 MB,
  problem 145: 16 MB). Exceeding the cap while a complete verified answer is required => 0 (answer 12: no legitimate output is anywhere near this size).
* Scores are printed with 6 decimals; all formulas below are the statement's formulas verbatim, with the "x = 0 => 100" branch kept
  where it can occur and the `L(x) <= 60` test done in floating point exactly as written (the two branches agree at the boundary).
* References are computed from the test input and constants only (answer 15), except 112.

## Problem 6 — World Map
* Input has `T` scenarios (all tests have T=1); a multi-scenario output is read scenario by scenario and the points are averaged.
* Output format (answer 10): `K`, then **K row-length values each equal to K**, then the K*K grid, all whitespace-separated. `K` then grid without the row-length
  line is rejected; printing the scenario count is not allowed (it is read as `K`, and then fails the row-length check).
* Validity: `1 <= K <= 240` (K=0 cannot hold N>=1 colours, so the "x = 0" branch is unreachable), every colour 1..N present, every listed pair adjacent
  somewhere (side-adjacent cells), every adjacent pair of differently-coloured cells is a listed pair.
* Points: `a = 1.5N`, `L(K) = 60*max(0,(6-K/N)/4.5)`; `L<=60` (i.e. K>=1.5N) -> `L`, else `min(100, 60+ln(1.5N/K))`.

## Problem 11 — Palindrome Path
* The answer is the **first line** as printed. One trailing `\r` is removed (CRLF). Everything after the first line must be whitespace
  (blank lines are tolerated; my choice: any non-blank extra line => 0). A completely empty file is read as the empty move string (valid for a 1-cell maze).
* Trailing spaces are part of the string (answer 13): they break the palindrome. Any character other than `L R U D` is a no-op step that counts toward the
  length and the palindrome test (so lowercase fails in practice). Length > 10^6 => 0.
* Simulation: start at (sr,sc), blocked/out-of-bounds moves stay put; valid iff palindrome, every blank cell visited, ends on the exit.
* Points: `b` = number of blank cells, `B = 12*b*max(n,m)`, `x = |S|`; `x=0` -> 100; else `L = 60*max(0,2-x/B)`, `L<=60` -> L, else `min(100, 60+ln(B/x))`.
* **`-1` handling**: a `-1` is a valid impossibility certificate (100 points) iff the blank cells are not all reachable from the start (a disconnected
  maze certainly has no solution). Otherwise `-1` => 0. I verified with my own constructive solver (BFS over (forward, backward) cell pairs, covering all cells)
  that tests 1-6 and 8 are solvable, and tests 7, 9, 10 have unreachable blank cells (2, 1 and 4 of them), so `-1` is the only valid answer there.
  See "Known gaps" for the general-instance limitation.

## Problem 15 — prefix/suffix block swap
* `m` must satisfy `0 <= m <= 4n`; each op `x>0, y>0, x+y<n` is applied as `[P|M|S] -> [S|M|P]`.
* Required final state = lexicographically smallest permutation reachable within 4n operations. For `n <= 8` it is computed exactly by BFS;
  for `n >= 9` it is assumed to be the identity (all tests have n=1000).
* Points: `m=0` (valid) -> 100; `L = 60*max(0,(4n-m)/(2n-1))`, `L<=60` -> L, else `min(100, 60+ln((2n+1)/m))`.

## Problem 112 — SphereSpread
* Reals are parsed with a strict decimal/scientific grammar (`nan`, `inf`, hex floats, `1,5` rejected).
* Point inside the unit sphere iff `x²+y²+z² <= 1 + 1e-9`. Claimed `min_dist` must satisfy `|claimed - actual| <= 1e-6 * max(1, actual)`; otherwise 0.
  `X` = the **claimed** value (answer 16). Points: `L = 60*X/R`; `L <= 60` -> L, else `min(100, 60 + ln(X/R))`; X=0 -> 0.
* `R` = first token of the reference file (answer 15/3). Missing / empty / non-positive => grader failure (exit 3, no POINTS line).
* **Reference files were produced by me** (the owner's stored values were not part of my inputs; only the anchors 0.1052 @ n=1000 and 0.3109 @ n=123
  are known). Procedure (`dev/p112/genref.cpp`): golden-angle (Fibonacci) spiral on the sphere surface, then a deliberately stopped repulsion relaxation; the iteration
  with minimum distance closest to a target `R(n) = ratio(n)*sqrt(4*pi/n)` is kept, where `ratio` is interpolated linearly in `ln n` between the anchors
  (0.9728 at n=123, 0.9385 at n=1000). Result: R(1000)=0.105207, R(123)=0.310943, R(990..999)=0.10524..0.10576, R(234)=0.22299, R(345)=0.18245, R(456)=0.15792, R(527)=0.14654,
  R(567)=0.14110, R(678)=0.12866, R(789)=0.11891, R(890)=0.11176. Each `.ref` file is a full output (claimed distance first, then the n points) and scores exactly 60.000 in the checker.

## Problem 145 — Number Loop construction (12x12)
* Template hard-coded (56 clue cells, checked at start-up). Per answer 6: each of the 12 lines has characters other than space and `0-3` stripped from **both ends**,
  the result must be **exactly 12 characters** (no padding: a row with stripped trailing spaces or an empty blank row => 0); `\r` and similar are stripped.
  Template blanks must be spaces, template `?` must be a digit allowed by the mode (mode 1 forbids `0`). Lines after the 12th must be empty (after removing `\r`); a
  non-empty extra line => 0 (my choice). Fewer than 12 lines => 0.
* Solution count: exact frontier (plug) DP over the 13x13 vertex grid (loop connectivity as parenthesis plugs, clue cells completed with a stored "required bottom edge" bit),
  counts saturate at 6. Validated against brute force on hundreds of random small grids (all shapes up to 5x5 cells, up to 1,222,363 solutions) and against the known
  numbers of cycles in n x n grid graphs (13, 213, 9349, 1222363, 487150371, 603841648931, 2318527339461265). Worst case found (all clues 2): ~0.87M states, 2 s CPU, 65 MB.
  If more than 1.8M states were ever reached (never observed) the count is treated as >= 6.
* Points exactly as in the statement: c=0 -> 0; c>=6: `1+9u`; c=5: `10+10u`; c=4: `20+10u`; c=3: `30+10u`; c=2: `40+10u`; c=1: `L=50+50u`, 100 if all 56 clues are 1,
  `L` if `L<=60`, else `min(100, 60+ln(44.8/(56(1-u))))`.

## Problem 210 — Military exercise
* Cell types come from the base lists (they agree with the `#`/`*` grid in all tests). Fighters may share cells; bases are consumed globally.
* Rules implemented exactly as in answers 4, 7, 8, 11: immediate in-order execution; one successful move per fighter per frame (failed moves neither cost fuel nor use the move);
  refuel/reload need only "standing on a blue base"; no clamping (over-capacity, over-supply, count<=0, attack count > carried => ignored); d=0 red bases are destroyed from the
  start (enterable, attacks ignored, never counted in V, counted in W); destroyed bases are enterable.
* Command lines are parsed line by line: exact token counts (`move id dir`, `attack id dir count`, `fuel id count`, `missile id count`), strict integers; anything else
  (unknown word, extra tokens, bad id/direction, blank lines, lines > 4096 chars) is silently ignored. A frame ends with a line that is exactly `OK` after trimming whitespace (`OK now` is ignored).
* After the 15000th `OK`, any non-whitespace byte => 0. Commands after the last `OK` (unclosed frame, within the limit) are executed. An empty output scores 0 (V=0).
* **Oversized output (answer 12, my judgement)**: more than 256 MB of output => 0 (it cannot be verified against the "nothing after the 15000th OK" rule, and no legitimate output is
  anywhere near that size: 15000 frames x 10 fighters is a few MB).
* Points: `W` = sum of all red values (incl. d=0); `W=0` -> 0; `Plow = 100V/W`; `Plow<=60` -> `Plow`, else `min(100, 60+ln(V/(0.6W)))`.

## Problem 213 — Sequence Shift
* `x` must satisfy `1 <= x <= n` (even when m=0), `0 <= m <= 230n`, each op `r-l+1 = x`, `1<=l<=r<=n`, `d in {0,1}`; `d=0` rotates the segment left (first element goes to the end), `d=1` right.
  The statement example was reproduced. Final sequence must be sorted.
* Points: sorted input with `T=0` -> 100; else `P_low = 60*max(0,(230n-T)/(207n))`; `P_low<=60` -> `P_low`, else `min(100, 60+ln(23n/T))`.

## Problem 22 — A+B Problem (tree decomposition)
* The required roads are the N-1 tree edges plus the ring edges between consecutive leaves (leaf = degree 1 in the tree, increasing order, wrap-around; self-loops dropped, duplicates merged).
* `1 <= K <= 4N`; each bag line is `size e1..e_size` with `size >= 0` (empty bag allowed, answer 14); elements in `[1,N]`; repeated elements are de-duplicated; only > 4 **distinct** elements is invalid.
  The K-1 edges must form a tree (no self-loops, no cycles/repeats, n-1 edges => connected). Every road must lie in some bag, every vertex must occur, and for each vertex the bags containing it
  must be connected (checked as: number of tree edges whose both endpoints contain it = occurrences - 1).
* Points: `a=3N`, `L = 60*max(0,(5N-K)/(2N))`; `L<=60` -> L, else `min(100, 60+ln(3N/K))`.

## Problem 225 — merging value-ordered sets
* `n <= cnt_E <= 2.2e6`; each merge `(u,v)` needs `1 <= u,v < current cnt` and `max(S_u) < min(S_v)`. The final `q` indices must lie in `[1,cnt_E]`.
* Set equality is checked exactly via size + two independent 64-bit random-sum signatures of the element set (sets built by merges are disjoint unions, so sums are exact up to a 2^-128-ish collision chance).
* Points: `P_low = 100*(1-cnt/2.2e6)`; `P_low<=60` -> `P_low`, else `min(100, 60+ln(880000/cnt))`.

## Problem 23 — A=B
* **Test strings are regenerated** from `Tid` following answers 1-2: `Tid mod 100` selects the family, `Tid div 100` seeds the randomness (my own generator, not the original one, so the random
  families are statistically but not literally identical). Families used by the 16 test files (Tid mod 100 = 1..16):
  1 four hand-picked pairs (2 positives); 2 100 random pairs with |s|=10, t a random slice of s mutated (one letter changed) with probability 60%; 3 100 "suffix" pairs (s, t = suffixes of a random
  10-letter string, all 10x10 offsets); 4 100 "prefix" pairs (all 10x10 prefix lengths); 5 `c^99 a` vs `c^9 b` and `c^9 a`; 6 `c^599 a` vs `c^99 b` and a random 500-letter s with its 250-letter middle slice;
  7-16 ten consecutive blocks (~119,246 strings each; the last has 119,250) of the 1092x1092 ordered pairs of {a,b,c}-strings of length 1..6 (length-then-lexicographic order). Any other Tid mod 100 falls back to family 2.
* **Input string = `s` + `S` + `t`, the separator being the literal capital letter `S`** (my reading of "sSt, S is the separator").
* Program parsing (answer 5): lines split on `\n`; exactly one terminating newline and CRLF are tolerated; any blank line (including an extra empty last line) or any space/illegal character => 0.
  Each line: exactly one `=`; left side 0-3 alphanumerics; right side 0-3 alphanumerics, optionally prefixed by the literal `(return)`; <= 1000 lines. An empty file is an empty program (it fails the answers).
* Interpreter: topmost applicable line, leftmost occurrence, `(return)` replaces the whole string and stops; the return line counts as an executed instruction. Limits per string: executions `<= 2*max(2L^2,50)`,
  length `<= 2*(2L+10)` at all times, with L the full input length including the separator. Output must be exactly `1`/`0`.
* **Whole file is 0 if any string fails** (answer 2); otherwise the file score is the mean of the per-string points (`x`=executions, `C=max(2L^2,50)`, `L(x)=60*max(0,(2C-x)/C)`, `L<=60` -> L, else `min(100,60+ln(C/x))`).
* Speed: incremental n-gram index (about 25 ns per executed instruction) plus `memmem` for the leftmost occurrence; a 119k-string block with a good program takes about 0.25 s, and a no-op loop
  such as `ca=ca` on the 701-character string is rejected after 0.6 s. A CPU guard (checked every 16384 executions and after every string) stops at 9 s => 0.
  Differentially tested against a naive interpreter on 13,000 random programs by me and about 2.7 million random runs (ASan/UBSan included) by an independent reviewer: no mismatch.

## Known gaps / assumptions that could differ from the original environment
1. **Problem 112 references** are regenerated, not the owner's stored numbers (only two anchors known and matched to 0.001%). If the original `.ref` files are available, copy them over
   `checkers/112/ref/<case>.ref` (only the first token matters).
2. **Problem 23 generator**: the exact random strings of the original are unknown, so the random families (2, 3, 4, 6's long string, and the `t` mutations) differ literally; the separator letter `S` is assumed;
   the owner mentioned strings of length 101 which I could not attribute to a family (I use 111 for the `c^99 a` pairs).
3. **Problem 11 `-1`**: certificate accepted iff some blank cell is unreachable from the start. A maze whose blank cells are all connected but still admits no palindromic walk would be (wrongly)
   treated as solvable; none of the 10 tests is like that (verified with my solver).
4. **Problem 15**: the target for `n >= 9` is assumed to be the sorted permutation (BFS for n <= 8).
5. **Problem 145**: more than 1.8M DP states would be treated as ">= 6 solutions" (never reached; worst case found 0.87M).
6. Extra non-blank content after the answer is rejected in problems 11 (extra line) and 145 (extra line), by analogy with answer 9; the statement/answers do not say this explicitly.

## How it was tested (sources under `dev/`)
* An independent reviewer read checkers 210 and 23 against the rules and found no rule discrepancy; its two suggestions (a CPU guard inside a single string's run for 23, a longer line limit for 210) were applied.
* `dev/src/<id>.cpp` + `dev/common_block.h` are assembled by `dev/build.sh` into `checkers/<id>/check.cpp`.
* Problem 6: simulated-annealing map generator (`dev/p6/sa6.cpp`) + a Python re-implementation of the validity rules compared on 900 random mutations (0 mismatches).
* Problem 11: pair-BFS constructive solver (`dev/p11/solve11.cpp`) solved tests 1-6 and 8 (length 1.2k-2.1k, ~65 points).
* Problem 22: structural width-3 decomposition (`dev/p22/solve22b.cpp`, K~2N, ~60.4 points) accepted on all 10 tests; mutations rejected.
* Problem 225: value-segment-tree solver (`dev/p225/solve225.cpp`, 1.34M sets) accepted; mutations rejected.
* Problems 15 and 213: random scrambles of the sorted array with the inverse operation list as the answer.
* Problem 145: DP vs brute force / cycle enumeration (`dev/p145/test_dp.cpp`, `test_big.cpp`, `cyc.cpp`), planted-loop puzzles with 1-5 solutions (`dev/p145/uniq.cpp`).
* Problem 23: a correct A=B program (`dev/p23/gen_prog.py`, 147 lines, about 61.3 points) passes all 16 test files; many invalid-program and wrong-program cases rejected.
* Problem 210: hand-computed scenarios on test 1 and a custom d=0 map (values matched), CRLF/malformed lines, the 15000-frame rule, 300 MB junk output.
* Every checker was run on every provided input with empty, random-binary, 120 MB single-token, 60 MB whitespace outputs: exit code 0, `POINTS 0`, no crash, memory < 70 MB, < 2 s CPU.
