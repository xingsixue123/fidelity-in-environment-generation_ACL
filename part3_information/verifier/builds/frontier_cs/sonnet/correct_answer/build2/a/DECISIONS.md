# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp` + a copy of `reader.h`, a small defensive buffered token reader).
They are called as `check <input> <output> <ref>`, always print a final `POINTS <x>` line (x in [0,100]), never
exit abnormally on malformed contestant output (all parsing is bounds-checked, huge outputs are capped, `try/catch`
around everything) and were run under ASan/UBSan on valid, invalid, empty, random-binary, 50 MB, missing-file outputs.

Common conventions
* Tokens are whitespace separated; integers are `-?digits` (<= 18 digits) – `+5`, `1.0`, `0x10`, `1e3` are rejected
  as integers. Reals accept the usual `strtod` decimal/exponent syntax, but not `nan`/`inf`.
* Trailing non-whitespace tokens after a complete answer make the answer invalid (0 points); trailing whitespace is fine.
* "Invalid / infeasible => 0" everywhere unless a problem says otherwise below.
* The scoring formulas of the statements are implemented literally (`L(x)` lower band, `60+ln(a/x)` upper band,
  100-cap, special `x=0` rule). The only per-test reference file is for problem 112; all other references are
  closed-form functions of the input, so no `ref/` directory is needed for them.
* Everything was cross-checked on the ten supplied "reference solutions"; several of those are heuristics that are
  *wrong* on some tests (e.g. problem 15 ends with the last two elements swapped on 6 of the 10 inputs, problem 11 just prints `-1` for every feasible input); the checkers
  correctly give those 0 points. Where possible I also wrote independent verifiers (see `tools/tests`).

---------------------------------------------------------------------------------------------------------

## 6 – World Map
* Output format = the sample-grader format of the statement: per scenario `P`, then `Q[0..P-1]`, then the `P` rows.
  Parsed token-wise, so the "intentionally blank" third line is irrelevant. `Q[i]` must all equal `P` (square map),
  `1 <= K <= 240`, colours in `1..N`.
* Validity: every colour appears, every listed pair is realised by some side-adjacent cell pair, and every side-adjacent
  pair of different colours is a listed pair. (A listed pair is checked in both orientations.)
* Test inputs all have `T=1`; for `T>1` the file score is the mean of the scenario scores and *any* invalid scenario
  makes the whole file 0 (the scenarios are parsed sequentially, so a broken one cannot be resynchronised).
* Score per scenario: `x=K`, `a=1.5N`, `L=60*max(0,(6-K/N)/4.5)`; `L<=60` -> `L` (this covers `K>=1.5N`), otherwise
  `min(100,60+ln(1.5N/K))`.

## 11 – Palindrome Path
* Output: one line; `-1`, an empty line / empty file (zero moves) or a string over `{L,R,U,D}`. Leading/trailing
  whitespace is stripped; any internal whitespace or other character is invalid; length `<= 1e6`.
* Existence of a solution: I decided "solution exists iff all blank cells are connected to the start" (the exit is
  then automatically reachable). I verified by exhaustive search that every connected blank set on all grids up to
  3x3 / 2x4 / 1x5 and every (start, exit) pair has a palindromic walk (`tools/tests/11`), so the rule is sound.
  Consequences: `-1` on a disconnected instance = 100 points (the "impossibility certificate"); `-1` on a connected
  instance = 0; a move string on a disconnected instance = 0 (it cannot visit all cells anyway).
  In the supplied tests 7, 9, 10 are disconnected, the other seven are connected.
* Simulation follows the statement (bumping into walls/blocked cells = stay). Valid iff palindrome, all blank cells
  visited (start counted), ends at the exit.
* Score: `x=|S|`, `b` = number of blank cells (all `1`s, also unreachable ones), `B=12*b*max(n,m)`;
  `x=0` -> 100; `L=60*max(0,2-x/B)`; `L<=60` -> `L`, else `min(100,60+ln(B/x))`.

## 15 – lexicographically smallest permutation with prefix/suffix swaps
* Operation list: `m`, then `m` lines `x y`; requires `0<=m<=4n`, `x,y>=1`, `x+y<n`; operations are simulated.
* "Lexicographically smallest permutation reachable within 4n operations" is the identity for every n >= 9
  (the supplied solution + a 4-operation tail fix `(1,2),(1,n-2),(1,2),(2,2)` sorts all ten tests in <= 2n+4 operations,
  `tools/tests/15/fix15.py`). For n <= 8 the checker computes the target exactly by BFS over all reachable
  permutations within depth `4n` (e.g. for n=3 only `p` and its reversal are reachable). Tests only have n=1000.
* The final permutation must equal that target, otherwise 0 (no partial credit for "less sorted" outputs).
* Score: `x=m`, `a=2n+1`; `x=0` (already sorted, empty sequence) -> 100; `L=60*max(0,(4n-x)/(2n-1))`;
  `L<=60` -> `L`, else `min(100,60+ln((2n+1)/x))`.

## 22 – A+B Problem (tree decomposition)
* Input graph = tree edges `(p_i, i+1)` + ring edges between consecutive leaves (degree-1 vertices of the tree in
  increasing order, cyclically; the root has degree >= 2 so it is never a leaf).
* Output parsed token-wise: `K` (`1<=K<=4N`), `K` bags `|X|, elements` (`0<=|X|<=4`, elements in `1..N`, no duplicates
  inside a bag), then `K-1` edges `(a,b)`, `1<=a,b<=K`, `a != b`.
* Validity: edges form a tree (union-find: no cycle and exactly K-1 edges => connected); each original road lies inside
  one bag (all pairs of all bags are hashed); for each vertex `j`, bags containing `j` are non-empty and connected
  (checked as `#bags - #tree-edges-with-both-ends-containing-j == 1`, valid because the decomposition is a forest).
* Score: `x=K`, `a=3N`, `L=60*max(0,(5N-x)/(2N))`; `L<=60` -> `L` else `min(100,60+ln(3N/K))`.
* Cross-validated against an independent brute-force Python validator on 1800+ random mutations (`tools/tests/22`).

## 23 – A=B
* The contestant output is the program. Parsing: blank lines are ignored, each other line is trimmed of surrounding
  whitespace and must contain exactly one `=`; `string1`/`string2` consist of `[A-Za-z0-9]` only and have length <= 3;
  the form `string1=(return)string2` is recognised by the literal text `(return)` directly after `=`; anything else
  with parentheses is illegal. At most 1000 instructions. Any parse error -> 0 for the whole file.
* Semantics: first applicable line in program order; the empty `string1` always applies and matches at position 0
  (so `=x` prepends); leftmost occurrence is replaced; `(return)` replaces the entire string by `string2` and stops;
  no applicable line -> the current string is the output. Every executed line (including the final return) counts.
* Test strings: the statement does not say how the hidden checker generates them, so I generate them from `Tid`
  (seeded Mersenne twister): 18 strings `sSt` over `{a,b,c}` (literal capital `S` as separator), 3 <= L <= 1000:
  tiny cases, medium random cases (some with a one-letter mutation of an occurring `t`), and large adversarial ones
  (t = suffix of s with |s|~|t|, periodic `abab..` with a near-miss `t`, `a^n` vs `a^(m-1)b`, `t` longer than `s`,
  very long `s` with short absent `t`), plus 3 fixed corner cases.
* Per sub-case: answer must be exactly `1`/`0` (substring test), executed instructions `<= 2*max(2L^2,50)` and the
  string length never above `2*(2L+10)`, `L` = length of the whole input string `sSt`. Points use
  `x=#executed`, `C=max(2L^2,50)`, `L=60*max(0,(2C-x)/C)`, `L<=60` -> `L`, else `min(100,60+ln(C/x))`.
* **Judgement call:** a failing sub-case (wrong answer, limits exceeded) scores 0 *for that sub-case only*, and the file
  score is the mean over sub-cases ("score each subcase separately"). The alternative reading (one failure = whole file 0)
  would be a one-line change but gives the constant-`0` program 0 instead of ~28 on every file. Program-level errors
  (syntax, >1000 lines, bad characters) give 0 for the file.
* Interpreter: counts of all substrings of length 1..3 are maintained incrementally, so "first applicable rule" is a
  bit-scan, the leftmost occurrence is found with `memmem`. Verified against a naive Python interpreter on 18000
  random (program, input, limit) triples (`tools/tests/23`). A CPU guard (8 s) marks remaining sub-cases as failed
  for pathological programs; the supplied reference program needs ~1.2 s for all 18 sub-cases.

## 112 – SphereSpread
* Output: `min_dist` then `n` lines `x y z`. Validity: exactly 1+3n real tokens; `x^2+y^2+z^2 <= 1+1e-9`;
  `|claimed - actual| <= 1e-6*max(1,actual)`. The score uses the **actual** minimum distance (computed in long
  double), not the claimed one. `X=0` (coincident points) -> 0 points.
* Reference `R` = `checkers/112/ref/<case>.ref` (one real). I computed it with my own optimiser (`tools/112/opt.cpp`:
  soft-sphere jamming with FIRE minimisation, FCC-lattice and random starts, basin hopping, ~8-10 min per instance and
  start, `tools/112/assemble.py`). It is *not* a proven optimum (typically ~0.185 for n~1000, a bit below the best
  known); because deleting a point never decreases the minimum distance, `R(n)` is taken as the best distance found
  for any test size `n' >= n` (so `R` is monotone non-increasing in n). A contestant matching `R` gets 60;
  `P = 60*X/R` below, `min(100, 60+ln(X/R))` above (so beating my `R` by 1 % gives about +1 point).
  If the ref file is missing/unparsable the checker falls back to a density estimate (0.6) so it never crashes.

## 145 – Number Loop construction
* Input `0/1` selects the allowed digits (`0..3` or `1..3`). Output must be exactly 12 lines of 12 characters, blanks
  exactly where the template has blanks, an allowed digit where it has `?`. Lines shorter than 12 are right-padded with
  blanks before checking (so harnesses that strip trailing spaces do not zero a correct puzzle); longer lines, wrong
  line count (trailing empty lines are tolerated) or a non-blank/blank mismatch -> 0.
* The number of valid loops is computed exactly (saturating at 6) with a frontier/plug DP over the 13x13 vertices
  (single loop, vertex degree 0/2, clue sums). Verified against brute force on 800+ random small grids and against an
  independent DFS counter on 16 puzzles of the real template (`tools/tests/145`). Typical time is milliseconds; the
  worst case I found (all clues `2`) needs ~1.5 s CPU; a CPU guard at 7.5 s assumes "c >= 6" (never seen in practice).
* Score exactly as in the statement (`c=0:0`, `c>=6: 1+9u`, ..., `c=1: 50+50u`, and in the unique bucket
  `E=56(1-u)`, `a=44.8`, 100 for all ones, `60+ln(44.8/E)` above 60). `u` = (#clue cells equal to 1)/56.

## 210 – Military exercise (blue side)
The statement leaves the simulator semantics partly open; chosen:
* Output is read line by line; a line `OK` ends a frame; at most 15000 frames are executed (later lines ignored).
  Commands of a final frame that has no terminating `OK` are still executed (as one more frame). Empty lines ignored.
* A line is a command only if it is exactly `move id dir`, `attack id dir count`, `fuel id count` or `missile id count`
  with integer tokens, `0<=id<k`, `0<=dir<=3`; anything else is silently ignored (as the statement says) and does not
  invalidate the file. Commands are executed in file order within a frame.
* `move`: at most **one successful move per fighter per frame** (later moves of that fighter in the same frame are
  ignored), needs fuel >= 1, in-bounds target, and the target must not be an undestroyed red base. Costs 1 fuel.
* `attack`: target (adjacent in direction `dir`) must be an undestroyed red base, `0 <= count <= missiles carried`
  (otherwise ignored); exactly `count` missiles are consumed even if more than needed, the base is destroyed when the
  cumulative count reaches its defence `d` (checked at attack time). Several attacks per fighter per frame are allowed.
  Red bases with `d=0` (present in tests 2 and 3) are **not** destroyed initially: they block movement until one
  attack command (any `count`, also 0) hits them – this keeps them as "work to do" and equals what a literal simulator
  (`def -= count; if def <= 0 destroyed`) does.
* `fuel`/`missile`: fighter must stand on a blue base *at that moment*; `count >= 1`; the amount transferred is
  clamped to `min(count, base supply left, tank/magazine room)` (the statement's "up to"). Supplies are shared and
  depleted. No limit on the number of such commands per frame.
* Score: `V` = sum of values of destroyed red bases, `W` = sum of all red values (`W=0` -> 0 points); `P_low=100V/W`;
  `P_low<=60` -> `P_low`, else `min(100,60+ln(V/(0.6W)))`.

## 213 – Sequence Shift
* Output: `x`, `m`, then `m` lines `l r d`. Requires `0<=m<=230n`, `r-l+1=x`, `1<=l<=r<=n`, `d in {0,1}`
  (`1` = right shift: last element goes to the front; `0` = left shift – matches the statement example).
  `x` must be in `1..n` when `m>0` (for `m=0` any integer is accepted). Final array must be sorted.
* Score: `T=m`; `T=0` -> 100; `L=60*max(0,(230n-T)/(207n))`; `L<=60` -> `L`, else `min(100,60+ln(23n/T))`.

## 225 – Set merging
* Output parsed token-wise: `cnt_E` (`n<=cnt_E<=2.2e6`), `cnt_E-n` pairs `u v` (1-based, each `<=` current count),
  then `q` indices. Each merge needs `g(S_u) < f(S_v)` (tracked with per-set min/max). Required sets are verified by
  size + a 64-bit random-weight sum hash of the elements (sets merged under `g<f` are disjoint, so the hash of a union
  is the sum); collision probability ~1e-19 per set. Cross-validated with an exact Python model on 1800 mutations.
* Score: `P_low=100*(1-cnt_E/2.2e6)`; `P_low<=60` -> `P_low`, else `min(100,60+ln(880000/cnt_E))`.

---------------------------------------------------------------------------------------------------------

## Where I am least sure (all ten problems do have a working checker)
* **112** – `R` comes from my own optimiser, not from a proven/best-known packing; it is probably 1-4 % below the best
  known value for n~1000, i.e. contestants who find better packings are rewarded slightly more than with a perfect `R`
  (about +1 point per 1 % of distance).
* **23** – the hidden sub-case generator is unknown; my 18-string test set per `Tid` (see above) is a reasonable
  coverage of lengths 3..1000 and adversarial shapes, and the supplied reference program passes all 16 files, but a
  program that is only subtly wrong on shapes I do not generate would not be caught. Failing sub-cases score 0 each
  (not the whole file).
* **210** – simulator details the statement leaves open (one move per frame, `d=0` bases, unterminated last frame,
  clamping of `fuel`/`missile`, several attacks per frame) are listed above; they only matter for unusual submissions,
  except `d=0` which affects tests 2 and 3 (about 11 % of red bases there).
* **11** – "feasible iff the blank cells are connected" was verified exhaustively on small grids but not proved in
  general; it agrees with the intended answers for the three disconnected supplied tests (which are the `-1` tests).
* **15** – for n >= 9 the lexicographically smallest reachable permutation is assumed to be the identity (true for the
  supplied tests, shown constructively).
* **145** – the CPU guard (7.5 s) only exists as a safety net; the slowest puzzle I could construct needs ~1.5 s.

## Files
* `checkers/<id>/check.cpp`, `checkers/<id>/reader.h` – the checkers; `checkers/112/ref/<case>.ref` – reference distances.
* `tools/112/` – optimiser (`opt.cpp`), driver scripts, raw results (`out/`), `assemble.py` (writes the ref files).
* `tools/tests/` – brute-force / fuzz / cross-check programs used to validate the checkers; `tools/run_refs.sh` compiles
  every checker with the official command line and scores the supplied reference solutions on every test.
