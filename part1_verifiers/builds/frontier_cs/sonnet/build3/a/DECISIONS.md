# Checker decisions

Layout: `checkers/<id>/check.cpp` (C++17, self-contained, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`),
optional `checkers/<id>/ref/<case>.ref` (only problems 11 and 112 use one).
Every checker prints a one-line diagnostic and then `POINTS <x>` as the very last stdout line; messages are
sanitised to printable ASCII. Any malformed / infeasible output gives `POINTS 0`.

## Conventions that apply to every problem

* **Parsing is token based** (whitespace, blank lines and `\r` are irrelevant) except where the output *is* a
  text picture or a command log (145, 11, 210, 23). A token that is not a plain integer (`12abc`, `1e3`, `0x10`,
  `nan`, more than 18 digits) is malformed -> 0.
* **Extra tokens after a complete answer are invalid** (0 points), because the statements define an exact format.
  Exception: 210, where the statement says unparsable lines are ignored.
* **Scores follow the formulas in each statement literally**: lower band `L` when `L <= 60`, otherwise
  `min(100, 60 + ln(ratio))`; the `x = 0` special case gives 100 where the statement has one.
  Continuity at the 60-point reference was checked for every formula.
* Hard limits stated in the statement (operation counts, K, cnt, frames ...) are enforced; exceeding them is invalid (0), not
  merely a low score.
* Memory/time safety: all readers are streaming or bounded; junk, huge, binary and truncated outputs were fuzzed under
  `RLIMIT_AS=256MB`, `RLIMIT_CPU=10s` (no crash, no timeout).
* Where a hidden constant is needed it is derived only from the input or from a reference computed by me
  (see 11 and 112); nothing else is read from the reference file.

---

## 6 - World Map (IOI-style, K x K map)

* Contestant output = the "Sample Grader" format: `P`, then `Q[0..P-1]`, then `P` rows of colours. Parsed by tokens, so
  the "intentionally blank" line does not matter. All `Q[i]` must equal `P` (the map must be square), `1 <= P <= 240`.
* Input may contain `T` scenarios (the given tests all have `T = 1`). Each scenario is scored separately and the file
  score is the mean; an invalid scenario scores 0 and, because the stream cannot be re-synchronised, so do all later ones.
* Validity: colours in `1..N`, every colour present, every listed pair appears side by side at least once, every side-adjacent pair of
  different colours is a listed pair.
* Score: `x = K`, `a = 1.5 N`, `L = 60*max(0,(6-K/N)/4.5)`; `P = L` if `K/N >= 1.5`, else `min(100, 60+ln(1.5N/K))`.

## 11 - Palindrome Path

* "-1" is correct iff the instance is really impossible. Impossible means: some blank cell is not reachable from the start,
  or the exit is not reachable. Conversely I treat "all blank cells connected" as solvable: exhaustive search over all
  connected blank patterns of the 1x1..1x4, 2x2, 2x3, 2x4, 3x3 grids and all (start, exit) pairs found no unsolvable
  connected instance, and my own pair-state BFS solver found a palindromic walk for every connected test (tests 1-6, 8).
  Tests 7, 9, 10 are disconnected, so `-1` is right there (100 points) and any walk is wrong.
  `ref/<case>.ref` holds `SOLVABLE <len>` or `IMPOSSIBLE` (informational; `IMPOSSIBLE` is also honoured if present).
* Output handling: leading/trailing whitespace is trimmed (the statement forbids trailing blanks, but a stray one is harmless);
  the trimmed text must be exactly `-1` or a string over `LRUD` (possibly empty) of length <= 10^6, otherwise 0.
  An empty answer is only valid if it really solves the instance (single blank cell, start = exit) and then gets 100.
* Simulation: move into a blocked / outside cell = stay; all blank cells visited (start counts) and end at exit; palindrome.
* Score exactly as in the statement with `B = 12*b*max(n,m)`, `b` = number of blank cells.

## 15 - Prefix/suffix swap, lexicographically smallest permutation

* The target is "the lexicographically smallest permutation reachable within 4n operations". For `n <= 6` it is computed exactly by BFS
  (depth 4n) from the input. For `n >= 7` it is taken to be the identity. Justification: a separate BFS over *all* permutations for
  n = 4..9 showed the identity is reachable from every permutation (diameter <= 7 <= 4n); only `n = 3` is special (the single legal
  operation swaps the two ends, so the target is `min(p, reversed p)` - BFS handles it). For the real tests (n = 1000) my sorter reaches the
  identity with ~0.53 n operations on all ten files, so the assumption holds where it matters.
* Output: `m`, then `m` pairs `x y` with `x,y >= 1`, `x+y < n`, `0 <= m <= 4n`; the final permutation must equal the target.
* `m = 0` (only possible if the input already is the target) = 100 points; otherwise `L = 60*max(0,(4n-m)/(2n-1))`, `P = L`
  if `m >= 2n+1`, else `min(100, 60 + ln((2n+1)/m))`.

## 22 - Tree + outer ring tree decomposition (bags of size <= 4)

* Required edges = tree edges + ring edges between consecutive leaves (vertices with exactly one *tree* road, sorted),
  including the wrap-around edge.
* Validity checked exactly: `1 <= K <= 4N`; each bag size in `0..4` and equals the number of elements listed; elements in `1..N` and
  distinct inside a bag (a bag is a *set*); the `K-1` decomposition edges form a tree (union-find: no cycle, no self loop, no duplicate);
  each required edge lies inside some bag (all 6 pairs of every bag are collected and binary searched); each vertex occurs in at
  least one bag and its bags are connected (number of decomposition edges whose two bags both contain the vertex = number of
  bags containing it - 1, valid because the decomposition is a tree).
* Score: `a = 3N`, `L = 60*max(0,(5N-K)/(2N))`, `P = L` if `K >= 3N` else `min(100, 60+ln(3N/K))`.
* Empty bags are allowed (they are legal subsets).

## 225 - Merging sets

* The sets are never materialised. For each set I keep `(min, max, size, 64-bit sum of random per-value keys)`. A merge
  `S_u ∪ S_v` needs `max(S_u) < min(S_v)` (which also forbids `u = v`) and yields `(min u, max v, size u + size v, hash u + hash v)`.
  The required set `a[l..r]` is compared through prefix sums of the same keys and its size. A wrong set passes only with
  probability ~2^-64 per requirement (keys come from a fixed splitmix64 stream, not controllable by a contestant).
* `n <= cnt_E <= 2,200,000` is enforced; `u, v` must be existing sets (`< ` the index of the new set); the last line has exactly `q` ids in `[1, cnt_E]`;
  streaming reader (outputs are ~20-35 MB).
* Score: `P_low = 100*(1-cnt/2.2e6)`, `P = P_low` if `cnt >= 880000`, else `min(100, 60+ln(880000/cnt))`.

## 213 - Sequence Shift

* Output: `x`, `m`, then `m` lines `l r d` with `r-l+1 = x`, `1 <= l <= r <= n`, `d in {0,1}`; `0 <= m <= 230 n`. Direction 0 = left rotate
  (leftmost element goes to the right end), 1 = right rotate (rightmost goes to the left end) - verified against the statement's example.
* `x` must be in `[1, n]` when `m > 0`; when `m = 0` its value is ignored. Segment length 1 is allowed (no-op).
* Final sequence must be exactly `1..n`. Score: `T = m`; `T = 0` -> 100; `P_low = 60*max(0,(230n-T)/(207n))`,
  `P = P_low` if `T >= 23n`, else `min(100, 60+ln(23n/T))`.


## 145 - Number Loop construction

* **Counting solutions.** Exact plug / frontier DP over the 13x13 vertex grid (bracket-coded connectivity of the frontier plugs, a
  "required bottom edge" bit per clue column and a "loop already closed" flag), counts saturate at 6. Exactly one non-empty closed
  loop, vertex degree 0 or 2, clue cells exactly `d` selected sides, blank cells unconstrained.
  Validated against exhaustive edge-subset enumeration (220 random puzzles on 2x2..3x3, 2x3..4x2 grids) and against an independent DFS
  counter (120 loop-derived puzzles on 4x4, 4x5, 5x5; counts 0,1,2,4,5,>=6 all occur) with 0 mismatches. The 12x12 template itself was
  checked with: all-0 sample (>=6), unique-solution puzzles found by hill climbing (count 1), many random fills.
* **Cost.** Worst case I found is the all-`2` fill (weakest constraints): ~1.5 s CPU, ~70 MB. As a pure safety valve, if the DP is still running
  after 6 CPU seconds it stops and reports "6 or more solutions" (never triggered in my tests; documented because it is a heuristic).
* **Format.** Exactly 12 lines are read; every template `?` must be a digit (`0-3`, or `1-3` when the input is `1`), every template blank must be a space.
  Whitespace tolerance (deliberate): `\r` is dropped, a line shorter than 12 characters is padded with spaces (so a trailing blank lost by a harness is
  not fatal if the missing characters are template blanks - a missing *clue* is still invalid), surplus trailing spaces beyond column 12 are dropped,
  extra lines after line 12 must be blank. Anything else is 0.
* **Score.** `c` = loops (capped 6), `u` = (#clues equal to 1)/56. `c=0 -> 0; c>=6: 1+9u; 5: 10+10u; 4: 20+10u; 3: 30+10u; 2: 40+10u; 1: 50+50u`; for `c=1`
  with `L>60`, `E = 56(1-u)`, `P = min(100, 60+ln(44.8/E))` (100 if `E = 0`). Continuity at `u = 0.2` holds.

## 210 - Military Exercise (simulation)

Score uses only the statement's formula: `V` = total value of destroyed red bases, `W` = total red value (from the input; no reference file),
`P_low = 100 V/W`; if `P_low <= 60` that is the score, else `min(100, 60 + ln(V/(0.6 W)))` (so the maximum is about 60.51 at `V = W`).
Rules the statement leaves open and what I chose:

* Commands are executed in file order. A frame ends with a line exactly `OK` (after trimming). At most 15000 frames are simulated; later
  output is ignored. Commands after the last `OK` are executed as a final frame if frames remain. Blank lines are ignored.
* Malformed / unknown / infeasible lines are ignored (the statement says so); they never zero the file. Lines longer than 4096 chars are
  treated as malformed; at most 40 MB of output is looked at.
* `move id dir`: at most one successful move per fighter per frame; needs fuel >= 1; target must be inside the grid and not an
  undestroyed red base (blue bases, neutral cells and destroyed red bases are passable); several fighters may share a cell (not forbidden).
  Directions 0/1/2/3 = row-1 / row+1 / col-1 / col+1, coordinates `(row, col)` as in the input (checked against the sample map).
* `fuel id n` / `missile id n`: only on a blue base cell, `n > 0`; the transfer is **clamped** to `min(n, base's remaining supply, capacity - carried)`
  ("up to remaining base supply and tank capacity"); a transfer of 0 is an ignored command. Base supplies are finite and shared by all fighters.
* `attack id dir count`: target cell must hold an undestroyed red base; `0 <= count <= missiles carried`; exactly `count` missiles are consumed
  (surplus beyond the defence is wasted); the base is destroyed when the cumulative count reaches `d`. No limit on attacks per frame.
* **Defence 0 bases** (present in tests 2 and 3, ~10 % of the bases): they start intact (they block movement and count in `W`) and are destroyed by the first
  attack on them, even with `count = 0` (cumulative 0 >= d = 0). If the intended rule is "already destroyed at the start", a solution only gains
  from an attack-free pass; I judged the former more natural (the statement says an attack target "must contain a not-yet-destroyed red base").
* Fighters start with 0 fuel and 0 missiles and stand on a blue base.
* Tested with a greedy planner (dev/210): about 60.2-60.5 points on tests with enough supplies, 9 and 13 points on the two supply-starved
  tests (5 and 10), which is consistent with `V/W`.

## 23 - A=B

* Contestant output = an A=B program. Parsed line by line: blank lines are skipped, surrounding whitespace is trimmed (spaces are not in the allowed
  alphabet anyway), each line needs exactly one `=`; `string1` and `string2` (after an optional literal `(return)` prefix on the right-hand side)
  must have length <= 3 and use only `[A-Za-z0-9]`; at most 1000 instructions; anything else makes the whole file 0.
  `string1` may be empty (matches at position 0), `string2` may be empty.
* Semantics as in the statement: top-down first line whose `string1` occurs, leftmost occurrence replaced; `(return)` line replaces the **whole** string and halts;
  if no line applies the current string is the output. Every executed line (including the final return line) is one executed instruction.
* **Test strings.** The statement says the checker generates strings from `Tid`, but the generator is not given, so I use my own: a seeded
  (`mt19937_64`, seed from `Tid`) set of 26 strings `sSt` with the separator being the capital letter `S`
  (all 9 combinations with |s| = |t| = 1, then lengths 4,5,6,7,9,12,16,24,40,70,120,200,350,550,800,1000,1000), kinds: random, `t` inside `s`,
  `t` as a suffix, one-letter near miss, periodic `(ab)^k` with/without a changed last letter, all-`a` strings, binary random, `t` = prefix of `s`
  (possibly altered). The expected answer is `1` iff `t` occurs in `s`. Total length `L = |s|+1+|t|` (always <= 1000).
* Limits per string: executed instructions <= `2*max(2L^2,50)`, working-string length <= `2(2L+10)`. A string whose run exceeds a limit, ends with a wrong output
  or does not halt scores 0 **for that string only**; the test score is the mean over the 26 strings (the statement says "score each subcase separately").
* Per string: `x` = executed instructions, `C = max(2L^2, 50)`, `L(x) = 60 max(0, (2C-x)/C)`, `P = L(x)` if `x >= C`, else `min(100, 60+ln(C/x))`.
* Implementation: incremental interpreter (per-pattern occurrence counts + a bitset of applicable lines, `memmem` for the leftmost match): ~65 ns/step, a
  non-terminating program costs < 1 s in total. Differential-tested against a naive interpreter (24 000 random program/input pairs, 0 mismatches).
  A CPU guard (8 s) skips the remaining (largest) strings if ever hit; they would score 0.
* Caveat: the hidden grader's own string generator is unknown. A correct program will pass any valid input; only the *step-count* part of the score
  can differ if their strings are harder/easier than mine.

## 112 - SphereSpread (Tammes-type)

* **Reference `R`.** `checkers/112/ref/<case>.ref` holds one number: the best minimum pairwise distance my own optimiser found for that `n`
  (log-sum-exp repulsion with exponents 2..1024, basin hopping, then an augmented-Lagrangian max-min polish; 12 threads, ~1 h total; it reproduces the
  known optima for n = 2..30, e.g. n=4, 6, 12, 24, to ~1e-9). For n >= 120 the optimum is not known and my values are *not fully converged*
  (two independent runs differ by 1e-4..1e-3 relative; the best of all runs is used). So `R` is a strong but beatable reference: matching it gives exactly 60,
  a slightly better packing gives `60 + ln(X/R)` (e.g. +0.1 point for 10 % better), a worse one gives `60 X/R`.
  If the ref file is missing/empty the checker falls back to the min distance of a Fibonacci-spiral placement.
* **Parsing.** Exactly `1 + 3n` numeric tokens (decimal / exponent notation only; `nan`, `inf`, hex floats rejected); a different count is invalid.
* **Validity.** Every point must satisfy `|p| <= 1 + 1e-9`. The *actual* minimum distance is recomputed from the printed coordinates (O(n^2), no rescaling);
  the claimed `min_dist` must agree with it within `1e-6 * max(1, actual)` (so "absolute or relative 1e-6"), else 0.
* **Score.** `X` = recomputed minimum distance, `L = 60 X/R`; `P = L` if `X <= R`, else `min(100, 60 + ln(X/R))`. `X = 0` (coincident points) gives 0.

---

## Things that are imperfect / worth knowing

* **23 (A=B):** the hidden test-string generator is unknown; mine is a reasonable stand-in (correctness verdict is the same for any valid program, only step-count points can differ).
  The separator is assumed to be the capital letter `S`.
* **210:** the statement does not define several simulator details (see the list above, notably defence-0 bases, clamping of `fuel`/`missile`, several
  attacks per frame, shared cells). Scores of reasonable solutions are insensitive to these (max 60.51 by the statement's own formula).
* **112:** reference values for n >= 120 are strong heuristics, not proven optima.
* **145:** the solution counter has a heuristic CPU safety valve (reports ">= 6" after 6 s); it was never triggered (worst case I found: 1.5 s, 0.9 M DP states).
* **11:** "connected => solvable" is supported by exhaustive search on tiny mazes and by solving all connected tests, not by a general proof.
* **15:** for `n >= 7` the target permutation is assumed to be the identity (verified exhaustively for n = 4..9, and by construction on all real tests).

## How the checkers were tested

* Every checker was run on genuine solver outputs for all real test inputs where a solver exists (11: BFS solver; 6, 22, 225, 15, 213, 210, 23, 112: dedicated
  solvers/optimisers written in `dev/`) and on hand-made valid/invalid outputs (mutations: changed elements, truncation, duplicated/extra tokens, out-of-range values,
  limit violations, wrong answers).
* 145: DP vs brute force / DFS (340 puzzles), 23: interpreter vs naive interpreter (24 000 runs), 11: exhaustive tiny-maze solvability.
* All checkers were fuzzed with empty, binary, huge (51 MB), whitespace-only, NaN/Inf, overlong-line and mutated outputs under `RLIMIT_AS = 256 MB` and `RLIMIT_CPU = 10 s`:
  no crash, no timeout, always a final `POINTS` line.
* `dev/` holds the helper solvers, brute-force verifiers and generated sample outputs (not needed by the grader).
