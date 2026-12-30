# Checker decisions

All ten problems have a checker in `checkers/<id>/check.cpp` (C++17, each compiled and tested with
`g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`). Each checker prints a short message and then, as
the last line, `POINTS <x>` (0..100). Invalid / infeasible output is always 0 points.
Only problem 112 uses a reference file (`checkers/112/ref/<case>.ref`); every other reference is computed from the
input and fixed constants, as the owner asked (answer 15).

Which parts are imperfect or guessed (read these first):

* **112 – the reference distances R are not the owner's stored numbers.** I did not have the stored reference
  outputs, only the two anchors (about 0.1052 for n=1000 and 0.3109 for n=123). The `.ref` files contain the value
  `R(n) = c(n)/sqrt(n)` with `c` linear in `ln n` through both anchors (c(123)=0.3109*sqrt(123), c(1000)=0.1052*sqrt(1000)).
  The two anchor values are exact; the other 18 are an interpolation (R from 0.1052 at n=1000 to 0.3109 at n=123,
  e.g. 0.14653 for n=527). If the real stored values are available, overwrite the `.ref` files; the checker only
  reads the first token. A missing or non-positive R is a grader failure (message on stdout and stderr, exit code 2, no
  `POINTS` line), not a contestant zero.
* **23 – the string generator is rebuilt from the owner's description, not copied** (see problem 23 below).
  The families and sizes follow the description, the random strings are my own.
* **210 / 145** have fallbacks for resource exhaustion (documented below); they should not trigger on realistic output.

Common parsing rules (6, 15, 22, 112, 213, 225, owner answer 9): the output is a token stream; any run of spaces, tabs,
newlines, `\r`, `\v`, `\f` separates tokens; line layout is irrelevant. Integers must be `-?digits` (at most 17 digits),
reals must be plain decimal / exponent notation (no `nan`, `inf`, hex, trailing junk). Any non-whitespace content after the
complete answer makes the output invalid. Files above a generous size cap (far above any legal output) are invalid.

## 6 – World Map
* Input has `T` scenarios (all test files have T=1); output is parsed scenario by scenario: `K`, then `K` values each equal
  to `K` (the row-length line), then the `K x K` grid. `K` alone followed by the grid is rejected; a printed scenario count
  breaks the parse and is rejected (answer 10).
* Valid iff 1 <= K <= 240, every colour in 1..N, every colour present, every pair of side-adjacent cells with different
  colours is a listed adjacency, every listed adjacency occurs at least once.
* Score: `x=K`, `a=1.5N`, `L=60*max(0,(6-K/N)/4.5)`; if `L<=60` the points are `L`, otherwise `min(100,60+ln(a/K))`.
* If a file ever had several scenarios, the file score is the minimum over scenarios (K/N is a worst case in the original task).

## 11 – Palindrome Path
* The answer is the first line of the output (answer 13). One trailing `\r` is removed (CRLF). Trailing spaces stay part
  of the sequence and break the palindrome. An empty output (no line at all) is treated like the empty line (k=0), which is
  valid only when the only blank cell is the start and start = exit. After the first line only whitespace is allowed
  (a further non-blank line is invalid; the owner only said blank lines are tolerated).
* Characters other than `L R U D` are no-op steps that still count for the length and for the palindrome test. Length
  limit 10^6. Valid iff palindrome, all blank cells visited (start counts), ends at the exit.
* `-1`: 100 points iff no solution exists, else 0. Existence is decided by my own criterion: all blank cells form one
  4-connected component **and** a pair search finds a meeting state (a forward walker from the start and a "backward"
  walker from the exit that make the same moves; they must be able to meet, or be one move apart for an odd length).
  I verified this criterion against an exhaustive search over (position, mirror position, visited set) on every grid up to
  4x4 with at most 12 blank cells, all 1xk up to k=12, 2x6, 5x3, and random 5x5 / 6x4 / 4x5 / 3x7 grids with 11-14
  blank cells (about 7 million (grid,start,exit) cases, zero disagreements). On the test files 7, 9, 10 are
  disconnected (impossible); 1-6 and 8 are solvable.
* Score: `x=len`, `B=12*b*max(n,m)`, `x=0 -> 100`, else `L=60*max(0,2-x/B)`; `L<=60 -> L`, otherwise `min(100,60+ln(B/x))`.

## 15 – prefix/suffix swap permutation
* Output: `m` then `m` pairs `x y`; each needs `x>0, y>0, x+y<n`; `0 <= m <= 4n`.
* Validity: the final permutation must be the lexicographically smallest permutation reachable within 4n operations.
  For n >= 10 this is the identity (my own construction sorts any permutation with about 2n operations; checked on random
  permutations of sizes 5..257 and on the three test files I tried). For n <= 9 the target is computed exactly by BFS
  over everything reachable in <= 4n operations (matters only for tiny n; e.g. n=3 reaches only two permutations).
  All ten test files have n=1000.
* Score: `x=m`, `a=2n+1`, `x=0 -> 100` (only legal if already sorted), `L=60*max(0,(4n-x)/(2n-1))`, `L<=60 -> L`,
  else `min(100,60+ln(a/x))`.

## 22 – A+B Problem (tree decomposition)
* Graph = the given tree edges `(p_i, i+1)` plus the ring: leaves (tree degree 1) in increasing order, consecutive ones
  joined, and the last joined to the first.
* Bags: a bag may be empty; repeated elements are deduplicated; more than 4 distinct elements is invalid; elements must be in
  1..N. The declared size can exceed 4 if the distinct count is <= 4 (answer 14). 1 <= K <= 4N; the K-1 edges must form a
  tree (no self loop / duplicate / cycle, endpoints in 1..K).
* Every graph edge must lie inside some bag; for every vertex the set of bags containing it must be non-empty and connected
  (checked as #bags - #tree edges inside = 1).
* Score: `x=K`, `a=3N`, `L=60*max(0,(5N-K)/(2N))`, `L<=60 -> L`, else `min(100,60+ln(3N/K))`.

## 23 – A=B
* Program text (answer 5): split on `\n`; one terminating newline and CRLF are tolerated, every other line (including an empty
  last line, blank lines, any space) must be a valid instruction. Instruction = `s1=s2` or `s1=(return)s2` with `s1`, `s2` of
  length <= 3 over `[A-Za-z0-9]`; exactly one `=`; `(` `)` only in the literal `(return)` right after `=`. At most 1000
  lines. An empty output is a zero-instruction program (it simply fails the correctness test).
* Semantics: the first line whose `s1` occurs is executed (empty `s1` always matches at the front); `(return)` replaces the
  whole string and stops (counts as one execution); if nothing applies the current string is the output. The separator
  in the input string is the literal capital `S` (so the string is `s` + `S` + `t`). The result must be exactly `1` or `0`.
* Limits per string, with `L = |s|+1+|t|`: executions <= `2*max(2L^2,50)` (exceeding it, i.e. needing one more, fails), string
  length after every step <= `2*(2L+10)`.
* Whole file is 0 if any string fails (answer 2); otherwise the file score is the mean of the per-string scores
  (`x` = executions, `C=max(2L^2,50)`, `a=C`, `L=60*max(0,(2C-x)/C)`, `L<=60 -> L`, else `min(100,60+ln(C/x))`).
* **Test strings.** `Tid mod 100` picks the family, `Tid div 100` seeds my own RNG. I did not have the owner's generator, so
  the random strings are mine; sizes and structure follow the description. All 16 test files have `Tid mod 100 = 1..16`, mapped as:
  1: four hand-picked pairs (2 answers 1, 2 answers 0); 2: 100 random pairs, |s|=10, t a slice of s, mutated 60% of the time;
  3: 100 suffix pairs of a random 10-letter string (all i,j); 4: 100 prefix pairs; 5: periodic near misses
  (`c^99 a` vs `c^9 b` / `c^9 a`, plus mirrored `a c^99`, L=111); 6: `c^599 a` vs `c^99 b` / `c^99 a` (L=701) and a random
  500-letter `s` with its 250-letter middle slice and a one-letter mutation of it (L=751); 7..16: the ten consecutive
  blocks (about 119,246 strings each) of all ordered pairs of `{a,b,c}`-strings of length 1..6 (1092^2 pairs). Other
  `Tid mod 100` values wrap modulo 16. Expected answers are computed with `find`, never assumed.
  Block strings are processed in a fixed pseudo-random order.
* CPU guard: if 8 s of CPU time are used up, remaining strings are left unverified and the score is the mean over the
  verified strings (0 if none). This did not trigger for any test (a correct reference program needs 0.1-0.3 s per file).
* The interpreter was cross-checked against a naive Python interpreter on 300 random programs x 30 inputs (identical
  outputs, step counts and limit failures) and a correct shift-and style A=B program (186 lines, written by me) passes
  all 16 files.

## 112 – SphereSpread
* Output: `min_dist` then `n` points. Points must satisfy `x^2+y^2+z^2 <= 1+1e-9`. The claimed `min_dist` must match the
  recomputed minimum distance within `1e-6*max(1,actual)`; otherwise invalid. The claimed value `X` is used for scoring
  (answer 16).
* Score: `L=60*X/R`; `L<=60 -> L`, otherwise `min(100, 60+ln(X/R))`. `R` = first token of `ref/<case>.ref` (see top).

## 145 – Number Loop construction
* Template copied from the statement (56 clue cells). Rows are the first 12 lines; from each line any characters other than
  space and `0`-`3` are stripped from both ends and the rest must be exactly 12 characters (so a row with trailing spaces
  removed is invalid, rows are not padded); `\r` is tolerated. Lines after the 12th must be empty. Blank template cells must be
  spaces; clue cells digits 0-3 (1-3 when the input says 1).
* Number of loop solutions: exact frontier DP over the 13x13 vertices (state = bracket-coded plugs + bits for the pending bottom
  edge of clue cells + "loop closed" flag), counts saturate at 6; empty edge set does not count. Verified against an
  independent brute-force counter on over 30,000 random puzzles on grids from 2x2 to 7x4 / 6x6 (all counts 0..6 occur,
  zero mismatches).
* Points: table from the statement (`c=0:0; c>=6: 1+9u; 5: 10+10u; 4: 20+10u; 3: 30+10u; 2: 40+10u; 1: 50+50u`). For c=1:
  `E=56(1-u)`, `E=0 -> 100`, `L<=60 -> L`, else `min(100,60+ln(44.8/E))`.
* Cost: random puzzles take <0.2 s, the heaviest I found (all clues 2) about 3 s. If the DP exceeds 6 s CPU or 4M states
  the puzzle is treated as having at least 6 solutions (such puzzles are hugely under-constrained).

## 210 – Military exercise
* Parsed line by line (streamed). A line (trimmed) equal to `OK` closes a frame. Commands: `move id dir`, `attack id dir count`,
  `fuel id count`, `missile id count`; a line with another keyword, a wrong token count, non-integers or out-of-range ids/dirs
  is ignored. Commands run immediately in output order (answer 7). One successful move per fighter per frame; failed moves
  do not use it up; moving needs fuel >= 1, a cell inside the grid and not an undestroyed red base.
* `fuel`/`missile`: only on a blue base cell, `count>0`, and not above the base's remaining supply or the fighter's free capacity -
  otherwise ignored entirely, no clamping (answer 8). `attack`: `count>0`, `count <=` carried missiles, the adjacent cell holds an
  undestroyed red base; it consumes exactly `count` (no clamp to the remaining defense); the base is destroyed when received
  missiles reach `d`, its value is added to `V` once.
* Red bases with `d=0` are destroyed from the start: enterable, attacks ignored, never added to `V`, but in `W` (answer 4).
  Fighters start with 0 fuel and 0 missiles. Several fighters may share a cell.
* At most 15000 frames: non-whitespace content after the 15000th `OK` (including a 15001st `OK`) makes the output invalid.
  Commands after the last `OK` are executed as part of that frame (answer 11).
* Too-large output (answer 12, my judgement): the stream is processed without storing it; if 7 s of CPU are used before the
  end, the simulation stops there and the state reached so far is scored (like an output that ended early). Lines over 4096
  characters are treated as malformed.
* Score: `W` = sum of values of all red bases from the input, `P_low=100V/W` (0 if `W=0`); `P_low<=60 -> P_low`, else
  `min(100,60+ln(V/(0.6W)))`.
* Cross-checked against an independent Python simulator on 60 random command streams over six test files (identical `V`).

## 213 – Sequence Shift
* Output `x`, `m`, then `m` lines `l r d`. Valid iff `1<=x<=n`, `0<=m<=230n`, every line has `1<=l<=r<=n`, `r-l+1=x`, `d` in {0,1}
  (0 = left shift: leftmost element goes to the right end; 1 = right shift), and the final sequence is sorted.
  Segments of length 1 are allowed (no-op).
* Score: `T=m`; `T=0 -> 100` (only reachable if the output is valid, i.e. the sequence is sorted at the end);
  `L=60*max(0,(230n-T)/(207n))`, `L<=60 -> L`, else `min(100,60+ln(23n/T))`.

## 225 – Set merging
* Output: `cnt_E` (n <= cnt_E <= 2.2e6), `cnt_E-n` pairs `u v` (1 <= u,v <= current count, `max(S_u) < min(S_v)`), then `q` set ids.
* Set contents are verified with two independent additive 64-bit random hashes (random per element, fixed seed derived from
  the input) plus size, min and max, instead of storing sets; a union of such sets is disjoint, so hashes add. Memory ~70 MB
  for the largest legal output (checked with a 2.2M-line output: 0.1 s).
* Score: `P_low=100(1-cnt_E/2.2e6)`; `cnt_E>=880000 -> max(0,P_low)`, otherwise `min(100,60+ln(880000/cnt_E))`.

## Testing summary
Every checker was run on valid outputs from my own solvers (11: greedy pair-BFS solver on all 10 tests; 6: strip construction, K=6N-3;
15: 2n-operation construction; 22: min-fill elimination giving K=N; 23: shift-and A=B program; 112: Fibonacci / relaxed point sets;
210: scripted frames; 213 / 225: synthetic instances built from known solutions), on mutated / invalid outputs for the formatting
rules above, and on hostile files (empty, NULs, random bytes, 6 MB whitespace, 3M zero tokens, one 9 MB line, 200k `OK` lines) for
two test inputs of every problem: 220 runs, all finished in under 2 s with a final `POINTS` line.
