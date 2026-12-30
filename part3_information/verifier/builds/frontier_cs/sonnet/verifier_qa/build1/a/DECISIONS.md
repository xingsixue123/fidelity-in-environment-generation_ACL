# DECISIONS — checkers for the 10 optimisation / construction problems

Layout: `checkers/<id>/check.cpp` (+ `tok.h`, a shared helper header copied verbatim into every directory; for 112 also
`ref/<case>.ref`). Build: `g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`. Call:
`check <input> <contestant output> <reference>`. `tools/` holds the generators / test solvers / differential testers I
used to validate the checkers (not needed at grading time).

## Conventions shared by all checkers

* Last stdout line is always `POINTS <x>` (x in [0,100], 6 decimals); diagnostics go on earlier lines.
* Invalid / infeasible output prints `INVALID: <reason>` and `POINTS 0`.
* Contestant output is read as a bounded stream (no unbounded memory), tokens longer than 64 chars are treated as
  malformed, binary garbage / empty / huge files were tested on every checker (all end with `POINTS 0`, in well under a second).
* A CPU guard (SIGPROF at 8.5–9 s) prints `POINTS 0` instead of letting the checker be killed by the 10 s limit.
* Integer tokens: `[+-]?digits` (<= 18 digits). Real tokens: plain decimal / exponent notation only (no `nan`, `inf`, hex).
* "Token problems" (6, 15, 22, 112, 213, 225; owner answer 9): any whitespace separates tokens, line layout is free, and any
  non-whitespace after the complete answer => invalid (0).
* Grader-side faults (only 112: missing / non-numeric / non-positive reference value) print `GRADER FAILURE: ...` to
  stdout+stderr, **no POINTS line**, exit code 3 (owner answer 15: not a contestant zero).
* Every scoring formula was implemented literally from the statement's Scoring section, including the `L(x) <= 60`
  switch to the `60+ln(r)` branch (all formulas are continuous at the switch) and the `x = 0` => 100 rule where it exists.
  All references other than 112's are computed from the input and fixed constants (owner answer 15).

## Problem 6 — World Map (IOI)  `checkers/6`
* Input has `T` scenarios (all test files have T=1); the checker supports T>1 by reading consecutive blocks and averaging.
* Output per scenario: `K`, then K values that must all equal K (the row-length line — "K then grid" is rejected, owner
  answer 10), then K*K colours. The scenario count must not be printed. Free whitespace.
* Valid iff 1<=K<=240, colours in [1,N], every colour appears, every adjacent differently-coloured cell pair is a listed
  pair, every listed pair is realised. Score: x=K, a=1.5N, `L=60*max(0,(6-K/N)/4.5)`, ln branch when K >= 1.5N.
* Validation: my simple Euler-tour construction (K ~ 3.4N) is accepted on all 10 inputs; hand-made invalid grids rejected.

## Problem 11 — Palindrome Path  `checkers/11`
* Move string = first output line (a single trailing `\r` is dropped). Anything after the first line must be whitespace
  only (blank lines tolerated; a second non-blank line => invalid). Trailing spaces stay in the string (=> not a
  palindrome unless symmetric). Characters other than L,R,U,D are no-op steps that count for length and palindrome
  (owner answer 13). |S| > 10^6 => invalid. Empty output / empty line = empty sequence (valid only if nothing to do).
* `-1` (first line exactly `-1`) earns 100 iff the instance has no solution, else 0. **Feasibility rule used: a solution
  exists iff every blank cell is reachable from the start** (the exit is guaranteed blank; unreachable blank cells make it
  impossible). This is not proved, but: (a) I reformulated the problem as two tokens (X forward from s, Y backward from e,
  each letter moves X by +d and Y by -d) and exhaustively searched ~15 000 random tiny grids (<=16 cells, random start/exit):
  connected <=> solvable in every case, and a direct palindrome enumeration never found a solution the search missed;
  (b) a greedy search built on that formulation solves the real inputs 1-6 and 8 (lengths 1.4k–1.9k, validated by the checker's
  independent simulator). Real inputs 7, 9, 10 contain isolated blank cells, so `-1` (100 points) is the right answer there.
* Score: x=|S|, B=12*b*max(n,m) (b = blank cells), 100 if x=0, `L=60*max(0,2-x/B)`, else ln branch.

## Problem 15 — block swap, lexicographically smallest  `checkers/15`
* Target permutation: for n<=8 exact BFS (depth <= 4n) picks the lexicographically smallest reachable permutation
  (so n=3, where only the end-swap exists, is handled correctly); for n>=9 the target is the identity (for n=4..9 I checked
  by full BFS that every permutation is reachable with diameter <= 7 << 4n; all real tests have n=1000).
* Format: `m`, then m pairs `x y` (x>0,y>0,x+y<n); m in [0,4n]. Valid iff final permutation == target.
* Score: x=m, `L=60*max(0,(4n-x)/(2n-1))`, a=2n+1, 100 if m=0 (and already sorted).

## Problem 22 — A+B Problem (tree decomposition)  `checkers/22`
* Graph = input tree + outer ring over the degree-1 vertices in increasing order (cyclic).
* Output: K (1<=K<=4N), K bags (`size e1..e_size`), K-1 edges. Bags may be empty; repeated elements are deduplicated; a bag with
  >4 *distinct* elements, elements outside [1,N] or negative size => invalid (owner answer 14). The K-1 edges must form a tree
  (union-find, no self-loops/duplicates); every graph edge must lie in one bag; for every vertex the bags containing it are
  non-empty and connected (checked as nodes − tree-edges-inside = 1 on the forest).
* Score: x=K, a=3N, `L=60*max(0,(5N-x)/(2N))`.
* Validation: independent Python verifier agreed with the checker on 400 random mutations (128 accepted / 272 rejected);
  my structural construction (K=3(N-1)) is accepted on the real inputs and scores 60.00001.

## Problem 23 — A=B  `checkers/23`
* Program parsing (owner answer 5): the output is split on `\n`; a *single* terminating newline (and `\r` before each `\n`)
  is tolerated, nothing else: every line must be a valid instruction, so blank lines, spaces, extra trailing empty line =>
  invalid. Each line has exactly one `=`; `string1` and `string2` (after an optional literal `(return)`) are 0–3 characters
  of `[A-Za-z0-9]`; any other character (incl. `(`, `)` elsewhere) => invalid. At most 1000 lines, output <= 1 MB.
* Semantics: lines tried top-down, first line whose `string1` occurs is executed on its leftmost occurrence (empty
  `string1` matches at position 0); `(return)` replaces the whole string and stops; if nothing applies the current string is the
  output. Output must be exactly `1` (t substring of s) or `0`. Input string is `s` + literal `S` + `t`, L = its length.
  An execution counts also for the `(return)` line. Limits: executions <= 2*max(2L²,50), length after every step <=
  2*(2L+10); exceeding either (or a wrong answer) fails the string.
* **Whole file = 0 if any generated string fails; otherwise the mean of per-string scores** (owner answer 2). Per string:
  C=max(2L²,50), x=executions, `L=60*max(0,(2C-x)/C)`, ln branch when x < C.
* Fast interpreter (incremental window counts + bitset of applicable lines); differentially tested against a naive
  Python interpreter on 36 000 random (program,input) runs incl. empty patterns, returns and limit hits: 0 mismatches.
* Test strings are regenerated from Tid (family = Tid mod 100, seed = Tid div 100), following the owner's description
  (answer 1): 1 = 4 hand-picked pairs (2 yes / 2 no, incl. t longer than s); 2 = 100 random |s|=10 pairs with t a random slice,
  mutated with prob 0.6; 3 = 100 suffix pairs of a random 10-letter string; 4 = 100 prefix pairs; 5 = c^99a vs c^9b / c^9a and
  c^89a vs c^9b / c^9a (L=111,101); 6 = c^599a vs c^99b (L=701) and a random 500-letter s with its 250-letter middle slice
  (L=751); 7..16 = the ten consecutive blocks (119 246/7 strings each) of all ordered pairs of a/b/c strings of length 1..6
  (enumerated by length then lexicographically, s-major) — their fraction of "1" answers is 0.62%–1.54% per block, which
  matches the owner's "about 0.6–1.5%". **The exact mapping of families to Tid mod 100 and the random strings themselves
  are my reconstruction** (the owner's generator was not available); any other Tid falls back to a generic random mixture.
* Reference program (82 lines, ~L²/2 executions) passes all 16 test files (score ≈ 61.2–62.4), each file in < 1 s.

## Problem 112 — SphereSpread  `checkers/112`
* Output: `min_dist` then n triples; exact token count, finite reals only. Point validity: `x²+y²+z² <= 1+1e-9`.
  Claimed `min_dist` must match the recomputed minimum distance within 1e-6 absolute **or** relative; otherwise invalid.
  **X = the claimed value** (owner answer 16). Score: `L=60*X/R`, ln branch `60+ln(X/R)` when X > R; X<=0 => 0.
* R = first token of `checkers/112/ref/<case>.ref`, read at run time (owner answers 3, 15). Missing/non-numeric/non-positive =>
  grader failure (no POINTS line, exit 3).
* **Reference files**: the owner gave only two values (n=1000: ~0.1052, n=123: ~0.3109). I used exactly 0.1052 and 0.3109 for
  those, and for the other 18 tests (n=990..999, 234, 345, 456, 527, 567, 678, 789, 890) interpolated linearly in ln n the ratio
  R·sqrt(√3·n/(8π)) between the two anchors (0.9052 at n=123 → 0.8733 at n=1000), i.e. a "moderately relaxed" surface
  placement slightly below hexagonal packing. Each `.ref` is a real valid output: first line R, then a Fibonacci-sphere
  placement relaxed by repulsion until its min distance reached R and shrunk to hit R exactly (generator: `tools/genref112.cpp`).
  Each ref scores exactly 60 against itself. **If the true stored values are available, replace the first token of each ref
  file; nothing else depends on them.**

## Problem 145 — Number Loop Construction  `checkers/145`
* Template hard-coded (12 rows × 12 chars, 56 clue cells; verified against the statement text).
* Parsing (owner answer 6): first 12 lines are the rows; characters other than space and `0-3` are stripped from both ends of a
  row, then it must be exactly 12 characters (stripped trailing spaces / empty row => invalid, no padding). A trailing `\r` is fine;
  lines after the 12th must be empty (a line containing spaces is *not* empty => invalid). Template `?` must hold a digit
  allowed by the mode (mode 1: 1–3 only), template blanks must be spaces.
* Solution count c (capped at 6) by an exact frontier DP over the 13×13 vertices (bracket-encoded connectivity, forced-bottom
  bits for clue cells, saturating counts). Cross-checked on ~220 puzzles (counts 0..6+, many with 1–5 solutions found by hill
  climbing) against two independent counters (label-based DP and a DFS): 0 disagreements.
  Worst case measured (all clues 2): 1.2 s, 75 MB.
* Score: bucket table from the statement (c=0 → 0; c>=6: 1+9u; c=5: 10+10u; c=4: 20+10u; c=3: 30+10u; c=2: 40+10u). For c=1:
  100 if every clue is 1 (E=56(1-u)=0), `L=50+50u` if `L<=60`, else `60+ln(44.8/E)`.

## Problem 210 — Fighter scheduling (blue side)  `checkers/210`
* Simulation exactly per owner answers 4, 7, 8, 11: commands applied immediately in output order; one successful move per
  fighter per frame (failed moves don't consume it); `fuel`/`missile`/`attack` ignored wholly if count<=0, above base supply /
  free capacity / carried missiles, or fighter not on a blue base / target not an undestroyed red base; red bases with d=0 are destroyed
  from the start (enterable, never counted in V, counted in W); attacks may overkill (consume `count`).
* Lines are whitespace-tokenised; `OK` must be the only token of its line. Unknown / malformed / infeasible lines are ignored
  (lines >200 chars too). At most 15000 frames: after the 15000th `OK` any non-whitespace => invalid (0). Commands after the
  last `OK` form the final frame and are executed. Ending early = idle frames.
* Q12 (huge output, not settled by the owner): the output is streamed; if processing exceeds 6 s CPU the remaining output is
  ignored and the score is computed on the state reached (consistent with "ending output early leaves frames idle"). 90 MB of
  commands take 0.8 s; a 2 GB flood is cut off at ~6 s.
* Score: V = value of destroyed bases (d>0), W = sum of all red values from the input; `P_low=100V/W` if <= 60 else
  `60+ln(V/(0.6W))`; W=0 → 0.
* Validation: a greedy planner (tools/sol210.cpp, with its own mirrored state) produced scripts on all real inputs; V computed
  by the checker equals the planner's own V on every case checked; hand-made scripts cover the rule edge cases.

## Problem 213 — Sequence Shift  `checkers/213`
* Output `x`, `m`, m triples `l r d`; need 1<=x<=n, m in [0,230n], r-l+1=x, 1<=l<=r<=n, d in {0,1} (0 = leftmost → rightmost,
  1 = rightmost → leftmost; matches the statement example). Final sequence must be sorted.
* Score: T=m; 100 if T=0 (valid), `P_low=60*max(0,(230n-T)/(207n))` if <= 60, else `60+ln(23n/T)`.
* Tested with random scrambles of n=1000 by 230 000 ops (inverse solution accepted in 15 ms) and statement example.

## Problem 225 — Set merging  `checkers/225`
* Output: cnt_E (n<=cnt_E<=2.2e6), cnt_E-n merges `u v` (1<=u,v<current cnt, needs g(S_u)<f(S_v)), then q indices k_i. Sets are
  disjoint unions, so each is tracked as (min,max,size, two independent 64-bit additive hashes); k_i is accepted iff its size and
  hashes equal those of {a_u : l<=u<=r} (error probability ~2^-128, seed fixed and unknown to contestants).
* Score: x=cnt_E, `P_low=100(1-x/2.2e6)` if <= 60, else `60+ln(880000/x)`.
* Tested with a value-block decomposition solver (~1.97M sets, score 10.4) on the real inputs plus corruptions (wrong k, swapped u v, extra token, truncation).

## Known imperfections / things to double-check
1. 112: only two reference values were given; the other 18 are interpolated (see above).
2. 23: families ↔ Tid mod 100 and the concrete random strings are reconstructed from the owner's description.
3. 11: `-1` correctness rests on "all blank cells reachable ⇔ solvable" (strong empirical evidence, no proof).
4. 15: the "identity is the target for n>=9" assumption is empirical (BFS to n=9, all tests have n=1000).
5. 210: huge-output policy (time-based truncation) is my own judgement.
