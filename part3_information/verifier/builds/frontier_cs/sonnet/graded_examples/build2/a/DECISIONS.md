# Checker decisions (10 problems)

All checkers are `checkers/<id>/check.cpp` (C++17, self-contained, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`), called as `check <input> <output> <ref>`.
Every checker prints diagnostics first and `POINTS <x>` (x in [0,100]) as the last line, and always exits 0
(garbage / empty / missing / huge output gives `POINTS 0`, never a crash).

I validated every checker against the 3 graded examples per problem (`tools/cmp.py <id>`, `tools/build_all.sh`):
all per-case points agree with the owner's to <0.01, except problem 23 (see there: 0 / non-0 pattern agrees for all
48 cases, the non-zero values differ by at most ~1 point because the owner's string generator is unknown).

## General conventions (all problems)
* Token-based parsing for numeric outputs: integers must be plain decimal (`+`/`-` sign allowed), no `1.0`, no
  garbage tokens; anything unparsable or out of range = invalid = 0.
* **Trailing extra tokens after a complete answer = invalid (0)**, except where noted. Evidence: for problem 11 the
  owner gave 0 to seven outputs (cases 1-6 and 8 of ex1) whose first line was a fully valid palindrome walk but which had an extra line `x`
  after it. I applied the same strictness everywhere (no counter-evidence anywhere).
* Scoring formulas are implemented literally from each statement (lower band, `ln` band, cap 100,
  `x = 0` -> 100 where the statement says so). Where the statement's `P_low`/`L(x)` and the log branch are both
  given I use "if the lower-band value <= 60 take it, else min(100, 60+ln(r))".
* References: only problems 11 and 112 have `ref/<case>.ref` files (the others need no reference value).

## 11 – Palindrome Path
* Output must be at most one whitespace-separated token: `-1` or a string over `LRUD` (empty file / blank line = empty
  string). Length <= 10^6, palindrome, all blank cells visited (start counts), ends at the exit. Simulation with
  "blocked/outside = stay". Score by the statement: `x=|S|`, `B=12*b*max(n,m)`, `x=0 -> 100`,
  `L=60*max(0,2-x/B)`, `L<=60 -> L`, else `min(100,60+ln(B/x))`.
* `-1` earns 100 iff the instance is really impossible, else 0. Impossibility is decided by the checker itself:
  some blank cell (or the exit) is not reachable from the start -> no walk can visit it. In addition
  `ref/<case>.ref` holds `IMPOSSIBLE` / `SOLVABLE`. Result for the 10 tests: cases 7, 9, 10 are disconnected
  (impossible, `-1` = 100, matches the owner); cases 1-6, 8 are connected and **solvable** (proof: the first line of
  the graded example ex1 is a valid palindrome walk for each of them, my checker accepts it).
* Imperfection: for a *connected* maze I never accept `-1` (I have no general solvability test); this is
  irrelevant for the 10 shipped tests (all verified as above).
* Evidence-based quirk: ex1's valid walks followed by a stray `x` line get 0 (owner does the same).

## 112 – SphereSpread
* Output: `min_dist` then exactly n lines of 3 reals (no extra data; reals via strtod, no nan/inf/hex).
  Containment: `x^2+y^2+z^2 <= 1+1e-9`. Actual minimum distance computed in long double, claimed value must match
  within abs-or-rel 1e-6. The score uses the **actual** distance X.
* Reference `R`: recovered exactly from the graded examples. For every case ex1 is a valid placement with owner points
  `P<60`, so `R = 60*X/P`; the (invalid) ex2/ex3 outputs print the stored reference distance as their claimed value,
  which agrees with that derivation to ~1e-8 relative for all 20 cases, so the ref files contain the ex2 claimed
  values (15 digits). `P = 60*X/R` if `X<=R`, else `min(100, 60+ln(X/R))`.
* If a ref file were missing the checker falls back to log-log interpolation of the 20 known (n,R) pairs.

## 145 – Number Loop
* Exact solution counting: vertex-based frontier ("plug") DP with connectivity brackets and "pending bottom-edge"
  bits for the clue cells; counts saturate at 6. Verified against brute force on 460 random small grids (capped and
  uncapped). Worst case seen: ~0.9M DP states, 2.3 s, 50 MB.
* Output: exactly 12 lines of exactly 12 characters (a trailing `\r` and trailing newlines are tolerated; trailing
  spaces are significant as the statement says, so right-trimmed lines are invalid); template blanks must stay blank;
  clue cells must hold a digit 0..3 (1..3 in mode 1).
* Points: c=0 -> 0; c>=6: 1+9u; 5: 10+10u; 4: 20+10u; 3: 30+10u; 2: 40+10u; c=1: all-ones -> 100,
  `50+50u` if <=60 else `min(100,60+ln(44.8/(56(1-u))))`. (ex1: 21.79 = c=4,10 ones; 10.0 = c>=6 with 56 ones.)

## 15 – prefix/suffix swap sort
* `m` then m pairs `x y`; need `x>0,y>0,x+y<n`, `m<=4n`. The reachable lexicographically smallest permutation is the
  identity (graded ex1 sorts everything in 2n+1 ops), so the final permutation must be sorted, otherwise 0.
  `m=0` on an unsorted input is 0. Score: `a=2n+1`, `L=60*max(0,(4n-m)/(2n-1))`, `L<=60 -> L` else `min(100,60+ln(a/m))`.

## 213 – Sequence Shift
* `x` (1<=x<=n), `m` (0<=m<=230n), then m lines `l r d` with `r-l+1=x`, `d` in {0,1} (0 = rotate left, 1 = rotate right,
  per the statement's example). Final sequence must be sorted. `m=0` and sorted -> 100 (`x` still must be a valid length).
  Else `P_low=60*max(0,(230n-T)/(207n))`; if <=60 take it, else `min(100,60+ln(23n/T))`.

## 225 – merging sets
* `cnt_E` in [n, 2.2e6], then `cnt_E-n` merges `u v` (indices < the new index, `g(S_u)<f(S_v)` checked from tracked
  min/max), then q set ids. Set equality is checked with a 64-bit additive hash of the element set (disjoint unions make
  hashes additive) plus size - collision probability ~2^-64 per query. Score `P_low=100(1-cnt/2.2e6)`, `<=60 -> P_low`
  else `min(100,60+ln(880000/cnt))`.

## 22 – tree decomposition (tree + outer ring)
* Rebuild the ring from the input (leaves = degree-1 vertices ascending, consecutive pairs cyclic). Checks: `1<=K<=4N`,
  bag sizes 0..4, elements in 1..N and **no duplicate element inside a bag**, K-1 tree edges forming a tree (DSU, no
  self loops / duplicate edges), every vertex in >=1 bag, every vertex's bags connected (edges inside = bags-1), every
  road (tree and ring) inside some bag. Score: `a=3N`, `L=60*max(0,(5N-K)/(2N))`, `<=60 -> L` else `min(100,60+ln(3N/K))`.

## 6 – World Map
* Token parser accepts the sample-grader output (`P`, then the `Q` line, optional blank line, then rows); all `Q[i]` must
  equal `P` (square), `1<=K<=240`, colours 1..N, every colour used, every listed pair realised, no adjacent different
  colours outside the list. Score `a=1.5N`, `L=60*max(0,(6-K/N)/4.5)`, `<=60 -> L` else `min(100,60+ln(1.5N/K))`.
* If T>1 scenarios were present the file score is the mean of the scenario scores and any invalid scenario gives 0
  (all shipped tests have T=1).

## 210 – Military exercise (blue side)
* The statement leaves the simulator semantics open; I implemented them as follows (the graded ex1 outputs are fully
  legal, they reproduce the owner's scores exactly - 10/10 cases incl. 0.0 for empty outputs - but they cannot
  discriminate between the variants below):
  - a frame = lines up to an `OK` line; commands inside a frame execute in listed order; an unterminated last frame
    (no `OK`) is not executed; frames after the 15000th are ignored; output beyond 96 MB is ignored;
  - unknown / malformed / infeasible lines are ignored (wrong token count, non-integer, bad id/direction, negative or zero counts);
  - **at most one successful `move` per fighter per frame** (a 2nd move is ignored); attacks are not limited per frame;
  - a move needs fuel>=1, stays inside the grid, and may not enter an undestroyed red base; fighters may share cells;
  - `fuel`/`missile` need the fighter on a blue base and transfer `min(count, base supply, free capacity)` (clamped, not rejected);
  - `attack` needs an undestroyed red base in the adjacent cell, `0<count<=missiles carried`; it consumes exactly `count`
    (overkill allowed); a base dies when cumulative missiles >= d.
* Score: `W` = sum of all red values, `V` = value of destroyed bases; `P_low=100V/W`; if `<=60` take it, else
  `min(100,60+ln(V/(0.6W)))`; W=0 -> 0.

## 23 – A=B  (least certain checker)
* Program parsing: blank lines are ignored; every other line needs exactly one `=`; string1/string2 over `[A-Za-z0-9]`,
  length <=3, optional `(return)` prefix on the right side, no other parentheses; <=1000 instructions; anything else
  (including trailing spaces) = 0.
* Interpreter: exact A=B semantics (first executable line, leftmost occurrence, `(return)` ends the run, empty string1
  always matches). Fast implementation (pattern occurrence counters + SIMD scan, ~0.1-0.3 us per step), differentially tested
  against a naive interpreter. The executed-instruction count includes the final `(return)` line.
* The statement does not give the string generator ("generate from Tid"). Evidence from the graded examples:
  the owner's file score is **all-or-nothing** (the always-`0` program ex3 gets 0 on every file although it is right on
  every negative string; ex1 gets 0 on exactly 6 of 16 files) and ex1's program is correct iff |t|<=|s|.
  So I generate, deterministically from Tid (own splitmix RNG): all (s,t) with |s|,|t|<=2 over {a,b,c}, 60 random strings
  with L in 3..14, 40 with L in 15..60, plus 12 strings with L = 3,5,8,12,20,35,60,100,200,400,700,1000, from families:
  random, substring, near-miss, periodic, KMP-killers, prefix/suffix, unary, ... (input = `s` + `S` + `t`, `S` literal).
  **Files whose index `Tid%100` is 3,4,7,8,9,10 (the files where ex1 got 0) additionally contain strings with |t|>|s|;
  all other files only contain |t|<=|s|** (this reproduces ex1's 0/non-0 pattern exactly; it is an inference from
  the graded data, not something the statement says). Tids with index outside 1..16 use the full family set.
* Any wrong answer, or exceeding the limits (`2*max(2L^2,50)` instructions, string length `2(2L+10)`) on any string
  -> 0 for the whole file. Otherwise the file score is the mean over all generated strings of
  `P = min(100,60+ln(C/x))` if `x<C`, `60*(2C-x)/C` otherwise (`C=max(2l^2,50)`, l = input length incl. separator).
* Agreement with the owner: zero/non-zero identical on all 48 graded cases; non-zero values: mine 61.25-61.34 vs
  owner 61.21-62.33 (the owner's string mix is unknown). Worst-case runtime of the checker ~2-3 s (limits are
  chosen so that the total instruction budget of a file is ~8M).

## Summary of imperfect spots
* 23: generator is my own (see above); scores of correct programs differ slightly from the owner's.
* 210: simulator details (one move/frame, clamped refuel, unterminated last frame) are my reading of the statement.
* 11: `-1` for connected mazes is never accepted (all shipped connected mazes are verified solvable).
* All other problems: no known deviations.
