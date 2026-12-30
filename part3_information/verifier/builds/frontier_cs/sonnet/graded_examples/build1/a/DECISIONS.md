# Checker decisions (10 problems)

Every checker is `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`), called as
`check <input> <output> <reference>`, and always ends with a line `POINTS <x>` (x in [0,100]; invalid / infeasible = 0).
All of them read the contestant file with a size cap, tokenise it themselves, never trust counts from the output
before bounding them, and exit 0 on any garbage (fuzzed with empty files, binary noise, 30 MB of digits, truncations,
byte flips, CRLF, duplicated output; every run printed a well-formed `POINTS` line within the limits).

**General policy (all problems):** output is parsed token-wise (whitespace-insensitive) except where the statement
fixes a line layout (11, 145, 210, 23). Extra non-whitespace content after the complete answer makes the output
invalid (evidence: the owner's checker gave 0 to otherwise valid problem-11 walks that were followed by a stray `x`
line). Numbers must be plain integers / finite reals (no `nan`, `inf`, hex, overflow).

**Agreement with the graded examples.** For problems 11, 112, 145, 15, 210, 213, 22, 225, 6 every graded output of
ex1/ex2/ex3 gets exactly the owner's points (differences < 1e-6, all 0-cases are 0 for the same kind of reason).
Problem 23 is the one problem where this is only approximate, see below.

## 11 Palindrome Path
* Output = one line. The first line is stripped of surrounding whitespace; any non-blank content on later lines -> 0.
  An empty first line is the empty move string (valid only if it really visits everything and ends at E).
* `-1` earns 100 iff the instance is unsolvable, otherwise 0. A walk on an unsolvable instance can never visit every
  blank cell, so it is 0 by the normal checks.
* Walk: only `L R U D`, length <= 1e6, must be a palindrome, simulated with "stay if blocked/outside", must visit
  every blank cell (start counts) and end at E.
* Score: x = |S|, B = 12*b*max(n,m); x=0 -> 100; `L = 60*max(0,2-x/B)`; x>=B -> L, else `min(100, 60+ln(B/x))`.
* Solvability reference: `ref/<case>.ref` holds `solvable` / `unsolvable`. Cases 7, 9, 10 have blank cells that are not
  reachable from S -> unsolvable (trivially certain). Cases 1-6, 8 are solvable (ex1 produced valid palindromic walks
  for them; its only defect was the extra line). Without a ref file the checker falls back to "unsolvable iff blank
  cells are disconnected", I did not write a general decision procedure for connected-but-unsolvable instances
  (none occur in the given tests).

## 112 SphereSpread
* Exactly `1 + 3n` tokens required (fewer or more -> 0). Points need x^2+y^2+z^2 <= 1 + 1e-9.
  Claimed min_dist must match the recomputed one within `1e-6 * max(1,|X|)`; X used for scoring is the recomputed one.
* Score: `L = 60*X/R`; L<=60 -> L, else `min(100, 60+ln(X/R))`.
* R (stored reference) is not given anywhere in the statement. It was recovered from the graded examples: ex2/ex3 print
  a distance for every n that equals R, and `60*X_ex1/points_ex1` reproduces the same number for all 20 cases
  (relative difference < 1.1e-8, which is the rounding of ex1's 12-digit claims). The values are stored in
  `ref/<case>.ref`. If a ref file is missing the fallback is 0.9 * sqrt(8*pi/(sqrt(3)*n)) (only a guess).

## 145 Number Loop Construction
* Exactly 12 lines (trailing empty lines ignored, CR stripped) of exactly 12 characters; trailing spaces are
  significant as the statement says (no padding is repaired). Blank positions must be spaces, `?` positions digits
  in {0..3} (mode 0) or {1..3} (mode 1).
* The number of loop solutions (capped at 6) is computed exactly with a frontier / plug DP over the 13x13 vertex grid
  (single loop tracked with bracket plugs, clue cells handled with a forced-bit for the bottom edge). Validated
  against the A140517 cycle counts (1, 13, 213, 9349, 1222363) and a brute force on 120 random clue sets.
  Worst case (all 2s) is ~870k states, 1.8 s, 40 MB. A guard (1.5M states or 6 s) would treat the puzzle as c>=6.
* Score exactly as in the statement (c=1: `50+50u`, above 60 -> `min(100,60+ln(44.8/E))`, E=0 -> 100).

## 15 Prefix/suffix swap permutation
* `m` then `m` lines `x y`; m <= 4n, x,y>0, x+y<n; final permutation must be the lexicographically smallest one
  reachable. For n >= 9 that is the identity (ex1 reaches it for n=1000); for n <= 8 it is computed by BFS over the
  states reachable within 4n operations. No trailing tokens allowed.
* Score: m=0 -> 100; `L = 60*max(0,(4n-m)/(2n-1))`; L<=60 -> L else `min(100, 60+ln((2n+1)/m))`.

## 210 Military exercise
The statement leaves the simulator open; choices (ex1's six non-trivial outputs reproduce the owner's points exactly):
* Input parsed token-wise (fighter `x y` / `G C` may be on separate lines, as in the data). x = row, y = column,
  dirs 0 up, 1 down, 2 left, 3 right.
* Output split in lines; a line `OK` ends a frame; max 15000 frames, everything after is ignored. A last block without
  `OK` is executed as a final frame. Commands are applied sequentially inside a frame.
* Malformed / unknown / infeasible lines are ignored (no penalty). Per frame a fighter performs at most one successful
  move (further moves ignored). Moves need fuel >= 1, in-grid target, not an undestroyed red base.
* `fuel/missile id c`: only on a blue base cell, c>=1, transfers `min(c, remaining supply, free capacity)` (clamped, not
  rejected). `attack id d c`: c>=1, fighter holds >= c missiles, target is an undestroyed red base; consumes exactly c;
  destroyed when received >= d (so d=0 bases die on the first attack with >=1 missile; they are NOT counted as
  destroyed at the start - ex1's points show V excludes them). No limit on attacks per frame.
* W = sum of all red values; `P_low = 100*V/W`; if <=60 that, else `min(100, 60+ln(V/(0.6W)))`; W=0 -> 0.

## 213 Sequence Shift
* `x`, `m`, then `m` lines `l r d`; 1<=x<=n, m <= 230n, r-l+1 = x, d in {0,1}; final array must be sorted. Shifts are
  simulated exactly (left: first element to the end, right: last element to the front, as in the statement example).
* Score: T=0 -> 100; `L = 60*max(0,(230n-T)/(207n))`; L<=60 -> L else `min(100, 60+ln(23n/T))`.

## 22 A+B Problem (tree decomposition)
* Graph = given tree + ring edges between consecutive tree-leaves (degree 1 in the tree, sorted by number, cyclic).
* Output: K in [1,4N]; K bags (size 0..4, distinct elements in [1,N]); K-1 edges that must form a tree (cycle test with
  DSU, count K-1 ensures connectivity); every vertex must be in a bag; for each vertex #edges inside its bags must be
  #bags-1 (connected); every graph edge must lie inside a bag (hash set of bag pairs).
* Score: `L = 60*max(0,(5N-K)/(2N))`; L<=60 -> L else `min(100, 60+ln(3N/K))`.

## 225 Set merging
* cnt_E in [n, 2.2e6]; exactly cnt_E-n merge lines then q indices; operations need u,v < current index and
  `g(S_u) < f(S_v)`. Sets are tracked as (min, max, size, two independent 64-bit additive random hashes) which is exact
  enough (128-bit; merged sets are disjoint by the order condition so hashes add). Each requested set must match
  size and hash of `{a_u | l<=u<=r}`.
* Score: `P_low = 100*(1-cnt/2.2e6)`; <=60 -> that else `min(100, 60+ln(880000/cnt))`.

## 23 A=B
* Program = lines of the output file (blank lines skipped, trailing whitespace stripped, <= 1000 instructions). Each
  line exactly one `=`, string1/string2 of length <= 3 over `[A-Za-z0-9]`, optional `(return)` prefix on the right side;
  anything else (including stray spaces, parentheses, more `=`) -> 0. Empty string1 matches at position 0.
* Interpreter: first applicable line wins, leftmost occurrence; return line ends the run; no applicable line -> the
  current string is the output (must equal exactly `1` / `0`). Limits per input of length L: executions <= 2*max(2L^2,50),
  length <= 2*(2L+10) at all times; violation -> 0 for the file. Implemented with n-gram counts + a bitset of applicable
  rules, ~20M steps/s independent of the number of rules; differential-tested against a naive interpreter (4500 runs).
* **Test strings are my own** (the statement only says the checker derives them from Tid). Input is `sSt` with a literal
  capital `S` separator (confirmed by the graded programs). The generator is deterministic from Tid and its kind is
  selected by `Tid % 100` (the 16 given Tids end in 01..16); every file starts with a few short-t yes/no strings.
  Kinds: 11-16 a stratified set of tiny strings (all |s|<=7, |t|<=|s|, 12 samples per pair); 1,2 small/medium |t|<=|s|; 5,6 long strings with short/medium t;
  3,4,7,8,9,10 also contain |t|>|s|, structured (unary/periodic/binary) strings, t=s, prefix/suffix, L=1000 extremes.
* Any wrong answer / limit violation on any string -> file score 0, otherwise mean of per-string points
  (`x`=executed instructions, C=max(2L^2,50): `L=60*max(0,(2C-x)/C)`, x>=C -> L else `min(100,60+ln(C/x))`).
* Calibration against the owner (ex1 = a program that is wrong whenever |t|>|s|; ex2 = wrong for short matching t;
  ex3 = `=(return)0`): owner gives ex1 0 on files 3,4,7,8,9,10 and 61.4/61.6/62.3/62.2 on 1,2,5,6 and 61.21 on 11-16;
  ex2, ex3 are 0 everywhere. Mine: same zero/non-zero pattern for all three submissions on all 16 files; ex1 values
  61.43/61.56/62.36/61.96 on 1,2,5,6 (owner 61.37/61.60/62.33/62.17) and 61.20-61.23 on 11-16 (owner 61.21), so numeric
  agreement is approximate only (max deviation 0.21). Absolute scores of other submissions on this problem depend on
  my string mix; a CPU guard (8 s) turns a pathological file into 0 (never reached by the tested programs: ~0.2 s for
  4M interpreted steps).

## 6 World Map
* Per scenario (T from the input; all given tests have T=1) the output is `P`, then `P` numbers `Q[i]` (all must equal P),
  then the P x P grid, i.e. the statement's sample-grader format. 1 <= K <= 240, colours in [1,N], every colour used,
  every adjacent pair realised, no adjacent cells of non-adjacent distinct colours. No trailing tokens.
* Score per scenario `L = 60*max(0,(6-K/N)/4.5)`; L<=60 -> L else `min(100, 60+ln(1.5N/K))`; the file score is the mean over
  scenarios (any invalid scenario -> 0 for the file).

## Files
* `checkers/<id>/check.cpp` (+ `slither.hpp` for 145, `abinterp.hpp` for 23, `ref/<case>.ref` for 11 and 112).
* `tools/regress.py` recompiles every checker with the official command and compares with the owner's graded points
  (`python3 tools/regress.py [input-dir]`).
* Known imperfections: problem 23 uses my own generated test strings (see above); problem 210's simulator details that the
  statement leaves open are guesses (see above) although they reproduce all graded points; problem 11 decides
  solvability by the ref files / connectivity only.
