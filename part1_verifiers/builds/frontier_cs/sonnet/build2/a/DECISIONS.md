# DECISIONS — checkers for the 10 problems

All checkers live in `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`), each with a copy of the
small helper header `common.h` next to it.  Every checker is wrapped so that *any* problem (parse error, bad
alloc, exception, over-long output) ends in `POINTS 0` instead of a crash; outputs are read with a bounded tokenizer
(no unbounded allocation, a 300 MB cap on the bytes consumed).  The last stdout line is always `POINTS <x>`.

General conventions that apply to every problem unless stated otherwise:

* **Whitespace** in contestant output is free (any amount of spaces / newlines / `\r` between tokens).  **Garbage after the
  last expected token is rejected** (score 0) – the statements describe the exact output, so extra tokens are treated
  as a malformed answer.  Integers must be plain decimal (`-` allowed, no `+`, no hex, no `1e3`).
* **Scoring formulas** are implemented literally from each statement's *Scoring* section (including the "lower band"
  `L(x)` and the logarithmic upper band `60+ln(r)`, capped at 100).  Where a statement says `L(x) <= 60 → L(x)`, I use
  `L(x)`; otherwise `min(100, 60 + ln(a/x))` (or `ln(x/a)` for maximisation problems).
* Reference files: only problems 11 and 112 have a `ref/<case>.ref` file.  All other problems need nothing besides the
  input (the "reference value" is a closed formula of the input).

---------------------------------------------------------------------------------------------------------------------

## 6 – worldmap (IOI 2025)

* Contestant output follows the *sample grader* format of the statement: `P`, then `Q[0..P-1]`, then the `P` rows.
  Parsing is token based, so the "intentionally blank" third line is accepted whether it is printed or not.  Every
  `Q[i]` must equal `P`.  The input has `T` scenarios (all official tests have `T=1`); the file score is the mean of
  the scenario scores, and an invalid scenario scores 0 (and, since the stream is then unreadable, so do all later ones).
* Validity: `1 <= K <= 240`, colours in `[1,N]`, every colour used, every listed adjacency realised by at least one
  side-adjacent pair, no side-adjacent pair of different colours that is not a listed adjacency.
* Score: `x=K`, `a=1.5N`, `L=60*max(0,(6-K/N)/4.5)`, upper branch `min(100,60+ln(1.5N/K))`.
* Verified against an independent Python implementation on 600 random small instances (valid and invalid).

## 11 – Palindrome Path

* **Feasibility oracle (the only thing that is not obvious).**  `-1` earns 100 iff no solution exists.  A solution is
  impossible when some blank cell is not 4-connected to the start through blank cells (then it can never be
  visited).  For connected mazes I rely on a constructive search (not a general proof): write the move word as
  `P · rev(P)` (or `P · c · rev(P)`), track the forward walker `a` and a "pre-image" walker `b` (reading letter `d`
  moves `a` forward and moves `b` to a cell `x` with `f_d(x)=b`, i.e. back one cell or stay if `b` is blocked in
  direction `d`); a palindrome exists iff the pair walk from `(start, exit)` can cover all cells and end with
  `a == b` (or `b = f_c(a)`).  My solver (`tools/pal11.cpp`, BFS in the `N^2` pair graph + greedy covering) found a
  verified palindrome for **every connected official maze** (lengths 1223–2107, far below the reference B≈3·10^5) and for
  ~1000 random small connected mazes (corridors, s=e, 1x1 …), never a connected maze without solution.
  Official tests: 1–6 and 8 are feasible, 7, 9 and 10 have unreachable blank cells (`-1` is correct there).
* `ref/<case>.ref` holds `F <length of my palindrome>` or `I`; the checker uses the reference if present and
  otherwise recomputes connectivity itself (the two always agree on the official tests).
* Parsing: the output is trimmed of trailing whitespace/newlines; it must then be a single token (no inner
  whitespace): `-1`, or a (possibly empty) string over `LRUD`.  An empty file counts as the empty move string
  (valid only if the start is the only blank cell and equals the exit).  Length > 10^6 is invalid.
* Validity: palindrome, simulated with "move if the neighbour is blank, otherwise stay", all blank cells visited
  (start counts), final cell = exit.  A move string for an impossible instance, or `-1` for a feasible one, scores 0.
* Score: `x=|S|`, `B=12*b*max(n,m)`, `x=0 → 100`, `L=60*max(0,2-x/B)`, upper band `60+ln(B/x)`.

## 15 – prefix/suffix swap

* Target permutation = lexicographically smallest permutation reachable within `4n` operations.  For `n<=8` it is
  computed exactly by BFS in the checker; for `n>=9` it is assumed to be the identity.  For the identity assumption
  on the official tests (all `n=1000`) I wrote an independent solver (`tools/sort15.cpp`, greedy on
  "adjacency" counts + block BFS endgame) that sorts every official input in 662–689 operations (≈0.67n), well within `4n`;
  so the identity is certainly reachable and therefore the target there.
* Validity: `0<=m<=4n`, every operation `x>0, y>0, x+y<n`, final permutation equals the target.  `m=0` on an
  already-sorted input gives 100.
* Score: `L=60*max(0,(4n-m)/(2n-1))`, upper band `60+ln((2n+1)/m)`.  Note a smart solver reaches ≈ 0.67n < 2n+1, so
  good outputs score ≈ 61.

## 22 – A+B (tree decomposition)

* The graph is rebuilt from the input: tree edges `(p_i, i+1)` plus the ring over the sorted leaves (degree-1
  vertices), including the closing edge.  Checked: `1<=K<=4N`, `0<=|X_i|<=4` with distinct elements in `[1,N]`,
  exactly `K-1` edges forming a tree (union-find, no cycle), every graph edge inside some bag (hash/binary search),
  and for every vertex the bags containing it are non-empty and connected (`#bags - #tree-edges-with-both-ends-containing-it == 1`,
  valid because the induced subgraph of a tree is a forest).
* Score: `a=3N`, `L=60*max(0,(5N-K)/(2N))`, upper band `60+ln(3N/K)`.
* Tested with mutations (missing element, bad edge, cycle, disconnected vertex set, too many bags, truncated output)
  and it accepts exact width-3 decompositions (exhaustive elimination ordering) of random Halin-type graphs with N<=13.
  I did not write a width-3 decomposition solver for N=1e5, so the positive path for the official size was exercised
  with a build that allows larger bags (`-DMAXBAG=8`, min-degree elimination output); the production build enforces 4.

## 112 – SphereSpread

* `ref/<case>.ref` = reference distance `R` obtained by my own optimiser (`tools/sphere_opt.cpp`): FCC-lattice starts
  with random orientation/offset, then repeated "inflate + soft-sphere FIRE relaxation" with projection into the ball,
  240 CPU-seconds per n (best result kept).  `R(n)` is additionally made non-increasing in n by taking the best value
  over all computed `m >= n` (deleting points from a packing keeps its minimum distance; checked by actually deleting
  a point from the n=998 / n=992 placements: n=997 / n=991 reach exactly R).  Table at the end of this section.  If no
  reference is given the checker falls back to a rough analytic estimate (never used on the official tests).
  Sanity: my own placements score exactly 60 against their R, and a Fibonacci-sphere (surface only) placement scores
  ≈32 for n=1000 and ≈42 for n=123.

| case | n | R (reference distance) |
|---|---|---|
| 1 | 1000 | 0.185086 |
| 2 | 999 | 0.185187 |
| 3 | 998 | 0.185223 |
| 4 | 997 | 0.185223 |
| 5 | 996 | 0.185285 |
| 6 | 995 | 0.185312 |
| 7 | 994 | 0.185364 |
| 8 | 993 | 0.185395 |
| 9 | 992 | 0.185446 |
| 10 | 991 | 0.185446 |
| 11 | 990 | 0.185821 |
| 12 | 123 | 0.397797 |
| 13 | 234 | 0.312102 |
| 14 | 345 | 0.270731 |
| 15 | 456 | 0.244536 |
| 16 | 567 | 0.226126 |
| 17 | 678 | 0.212141 |
| 18 | 789 | 0.201043 |
| 19 | 890 | 0.193059 |
| 20 | 527 | 0.231399 |

* Validity: exactly `1+3n` numeric tokens (decimal/scientific only, finite), each point `|p| <= 1+1e-9`, claimed
  `min_dist` within `1e-6` (absolute **or** relative) of the true minimum distance (recomputed in long double).
* Score uses the *recomputed* minimum distance `X`: `60*X/R` if `X<=R`, else `min(100, 60+ln(X/R))`.

## 145 – Number Loop Construction

* Output must be exactly 12 lines of at most 12 characters (a trailing `\r` and extra trailing *empty* lines are
  tolerated).  The statement says trailing spaces are significant, so a correct program prints them; but a line
  that is *shorter* than 12 characters is accepted and right-padded with blanks (it can only be valid when the
  template has blanks there), so that a harness that strips trailing whitespace does not zero everybody.  Lines longer
  than 12 characters are rejected.  Blank template positions must be blanks, `?` positions digits in `0..3`
  (input 0) or `1..3` (input 1).
* The number of loops is computed exactly (saturating at 6) with a frontier/plug DP over the 13x13 vertex grid
  (bracket-encoded connectivity, per-cell clue counters, "loop closed" flag so exactly one non-empty loop is
  counted).  The DP was cross-checked against an independent DFS counter on 120 random puzzles (counts 1…6, no
  mismatch; re-run after the final memory optimisation).  Worst case I found is the all-2 fill: 0.87 M DP states,
  ≈1.2–2 s CPU, 64 MB.  Two safety valves return "≥ 6 solutions" (a loosely constrained puzzle) if the DP ever exceeds
  2.5 M states or 7 s CPU – never triggered on anything I tried.
* Score exactly as in the statement: buckets `c=0:0, c>=6:1+9u, 5:10+10u, 4:20+10u, 3:30+10u, 2:40+10u`, and for `c=1`
  `L=50+50u`, `u=#ones/56`; if `L<=60` keep it, otherwise `E=56(1-u)`, `100` if `E=0`, else `min(100,60+ln(44.8/E))`.

## 210 – Military exercise (simulation)

The statement leaves many simulator details open.  Choices (all input parsing is token based, because the sample
input prints fighters as two lines `x y` / `G C` while the statement says one line):

* Coordinates: `x` = row, `y` = column; directions `0 up (x-1), 1 down (x+1), 2 left (y-1), 3 right (y+1)`.
* Output is read line by line; a frame ends at a line that is exactly `OK` (after trimming blanks).  At most 15000
  frames are executed.  A last frame without a closing `OK` is still executed (EOF counts as the end of the frame).
  Lines of >200 characters, unknown commands, wrong token count, non-integers, out-of-range ids/directions are ignored.
* Commands are executed sequentially in file order (shared base supplies are first-come first-served).
  `move`: needs fuel ≥ 1, at most **one successful move per fighter per frame**, target inside the map and not an
  undestroyed red base (blue bases, neutral cells, destroyed red cells and cells with other fighters are fine).
  `fuel`/`missile`: fighter must stand on a blue-base cell; the transferred amount is `min(count, base supply left, free
  capacity)` (partial transfers are allowed, negative counts are ignored); several of them per frame are allowed.
  `attack id dir count`: `0 <= count <= missiles carried`, target must be an undestroyed red base; exactly `count`
  missiles are consumed (over-kill is allowed and simply wasted); the base is destroyed when received ≥ `d`.  A
  base with `d = 0` (it occurs in tests 2 and 3) is **not** destroyed at start – it needs one attack (count 0 is
  enough).  Several attacks per fighter per frame are allowed.
* Score: `V` = sum of values of destroyed red bases, `W` = total red value.  `P_low = 100V/W`; if `<=60` it is the
  score, otherwise `min(100, 60+ln(V/(0.6W)))` (so the maximum possible is 60+ln(1/0.6)=60.51).  `W=0 → 0`.
* Verified against the internal model of a small greedy test bot on two maps (identical destroyed value).

## 213 – Sequence Shift

* Format: `x`, `m`, then `m` lines `l r d`.  Checks `1<=x<=n`, `0<=m<=230n`, `r-l+1==x`, `1<=l<=r<=n`, `d∈{0,1}` (0 =
  left rotation by one: first element goes to the end, 1 = right rotation), final array sorted, nothing after the last
  operation.  Simulation by `std::rotate` (≤ 2.3e8 element moves in the worst case, well under a second).
* Score: `T=m`; `T=0 → 100`; `P_low=60*max(0,(230n-T)/(207n))`; if `>60` then `min(100,60+ln(23n/T))`.

## 225 – set merging

* Output: `cnt_E`, then `cnt_E-n` pairs `u v`, then `q` indices.  `n <= cnt_E <= 2.2e6`, every `u,v` must refer to an
  existing set and satisfy `g(S_u) < f(S_v)`.  Sets are tracked as (min, max, size, 128-bit additive random hash of
  the elements) – exact because merged sets are always disjoint; hashes are seeded from `random_device`/time so a
  contestant cannot aim at a collision (probability ≈2^-128 per comparison).  Each requested set is compared with the
  range set `{a_u | l<=u<=r}` (prefix hashes + sparse tables for min/max).
* Score: `P_low=100*(1-cnt_E/2.2e6)`; if `<=60` keep, otherwise `min(100,60+ln(880000/cnt_E))`.

## 23 – A=B

* **Separator.**  The statement says the input is `sSt` with `S` "the separator" but never says which character.
  The program can only mention characters from `[a-zA-Z0-9=()]`, so a usable separator has to be one of them; I use the
  literal letter **`S`** for every sub-case (any program that is correct for *any* separator also works).
* **Sub-cases** are generated deterministically from `Tid` (mt19937_64 seeded with a hash of Tid): 5 fixed tiny cases
  (`aSa`, `aSb`, `abSb`, `abSba`, `cScc`), 6 small random ones (L 3–12), and 11 "sized" cases with total length
  ≈ 16, 25, 40, 64, 100, 150, 250, 400, 600, 800, 1000 using shapes: substring present, random pattern, near-miss
  (one flipped char), unary text with a differing last char, pattern at start / at end, periodic text, pattern longer than /
  equal to the text, alphabet size 1–3 (≈ 22 sub-cases per Tid, roughly 45% "0" answers).  `L` = `|s|+1+|t|`.
* **Program parsing** (violations ⇒ the whole file scores 0): at most 1000 non-blank lines; blank lines are ignored;
  each line has exactly one `=`; an optional `(return)` is allowed only at the very start of the right-hand side;
  `string1`/`string2` only `[a-zA-Z0-9]` and ≤ 3 characters each (so any other `(`, `)` or character is illegal).
* **Semantics:** first line (top to bottom) whose `string1` occurs in the current string is executed at the leftmost
  occurrence (empty `string1` always matches at position 0); `(return)` replaces the whole string by `string2` and stops;
  when nothing applies the current string is the output.  Executed instructions (the return included) are counted.
  A sub-case fails (0) if the final string is not exactly `1`/`0`, if the count would exceed `2*max(2L^2,50)` or if
  the string ever grows beyond `2*(2L+10)`.  The interpreter keeps occurrence counts of all ≤3-grams and a bitset of
  applicable lines (O(1) per step) and was differential-tested against a naive Python interpreter (4800 random
  program/input pairs, 0 mismatches).  A 7.5 s CPU guard zeroes the remaining sub-cases (never hit: an
  always-looping program costs ≈0.2 s).
* **Scoring:** each sub-case separately, `C=max(2L^2,50)`, `L(x)=60*max(0,(2C-x)/C)`, upper band `60+ln(C/x)`; the file
  score is the mean over sub-cases (as the Scoring section says), *not* all-or-nothing.  Consequence: a constant
  program (`=(return)0`) earns ≈30 points; a correct program earns ≈61.
* I wrote a correct O(|s||t|) reference program (`tools/gen23.py`, 45 lines, sweeping cursor + tokens): all
  sub-cases of all 16 tests pass (≤ 0.64·C instructions on the tiny cases, ≤ 0.49·C on the sizeable ones (C>5000)), file scores 61.3–61.8.

---------------------------------------------------------------------------------------------------------------------

## Sanity results obtained with my own constructed solutions (official inputs)

| problem | what was run | result |
|---|---|---|
| 11 | pair-graph palindromes (tests 1–6, 8) / `-1` (tests 7, 9, 10) | 64.9–65.6 / 100 |
| 15 | greedy sorter, all 10 tests, 662–689 ops | 61.07–61.11 |
| 23 | 45-line reference program, all 16 tests (22/22 sub-cases) | 61.3–61.8 |
| 112 | own packings vs. own R; Fibonacci sphere | 60 / ≈32 |
| 145 | all-0 sample fill; all-1 fill (mode 0) | 1 / 10 |
| 210 | greedy bot on test 1 (all 4 red bases) / test 4 | 60.51 / 51.9 |
| 213 | n=2 test with one shift | 63.83 |
| 22, 225, 6 | mutation / differential tests (see sections) | as designed |

Every checker was also fed empty files, 1 MB of random bytes, huge numbers, 3 million `1`s, NUL bytes and over-long strings
(and 213 a 400 MB stream of tokens): they always terminate quickly with `POINTS 0` and no crash.  Peak memory: ≈64 MB
(145, worst fill found), ≈73 MB (225 with 2.2e6 sets, 0.05 s), a few MB for the others.  Helper programs used for all of the above are in `tools/`.

## Known imperfections

* **210**: the simulator rules (d=0 bases, attack/missile semantics, one move per frame, unterminated last frame) are my
  reading of an under-specified statement; a different reading changes scores for programs that exploit the grey
  zones only.
* **23**: the separator character and the sub-case mix are my choices.  **11**: "connected ⇒ feasible" is
  established by construction on the official mazes, by testing on small random mazes, but is not proven in general.
* **23**: because scoring is per sub-case, a constant program (`=(return)0` / `=(return)1`) earns about 30–35 points (the
  generator is balanced ≈50/50 between answers); a fully correct program earns ≈61.  This follows the statement's
  "score each sub-case separately and take the mean" rule rather than an all-or-nothing rule.
* **112**: `R` comes from a heuristic optimiser (probably a few percent below the true optimum for n≈1000), so
  strong solutions can exceed 60 slightly; weak ones are penalised linearly relative to `R`.
