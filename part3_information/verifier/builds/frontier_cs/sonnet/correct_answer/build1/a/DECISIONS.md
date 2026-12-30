# Checker decisions (10 problems)

Layout: `checkers/<id>/check.cpp` (+ `ckcommon.h`, and `slither.h` for 145). Compile exactly as the environment does:
`g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`. Every checker is called as
`check <input> <contestant output> <reference file>` and ends its stdout with `POINTS <x>`.
Only problem 112 uses a reference file (`checkers/112/ref/<case>.ref`); all other score formulas are closed-form in the
input, so their reference files are not needed (an empty file is passed).

Conventions shared by all checkers
* Output is read as a stream with a byte cap (16–128 MB depending on the problem); anything longer is treated as
  malformed. Nothing is ever allocated proportionally to an unchecked number taken from the contestant output.
* Numbers are whitespace-separated tokens. Integers must be plain decimal integers (`1.0`, `1e3`, `+1`, `abc` are rejected).
  Whitespace layout (newlines vs spaces, trailing spaces/blank lines, CRLF) is not significant, except where stated
  (145, 210, 23 are line oriented). Extra tokens *after* a complete, valid answer are ignored.
  Exceptions: 11 (a second token after the move string is an error, because the answer is one string).
* The score formulas from the statements are implemented literally: `P = L(x)` if `L(x) <= 60`, otherwise
  `min(100, 60 + ln(r))`; infeasible / malformed output = 0; the result is clamped to [0, 100].
  All "x = 0" special cases are implemented (100 points when the objective is 0 and the output is valid).
* Where a statement leaves a validity rule open, I chose the reading that does not reject a clearly well-intended answer
  but never accepts something that violates a stated rule.

---------------------------------------------------------------------------------------------------------------------

## 11 – Palindrome Path
* Parsing: the move string is the single whitespace-delimited token of the output; an empty output (or just a newline)
  is the empty move string (allowed: "no moves needed"). Only `L R U D` are accepted (upper case); length <= 10^6.
  The string must be a palindrome, is simulated with the "bump = stay" rule, must visit every blank cell (start counts as
  visited) and end at the exit.
* `-1`: the instance is feasible iff every blank cell is reachable from the start (necessary, since the walk can never leave
  the component of the start; the exit is blank so it is then reachable too). For feasible instances `-1` scores 0, for
  infeasible ones `-1` scores 100 ("valid impossibility certificate") and anything else scores 0.
  Sufficiency (connected => a palindrome exists) is not proven in general, but I verified it on this test set with an
  explicit construction (`S = rev(R)·Tour·rev(Tour)·R`, R = a synchronising word to the exit): tests 1-6 and 8 are connected
  and have palindromic solutions (found by `tools/sol11.cpp`, ~4000 moves); tests 7, 9, 10 are disconnected, so `-1` is exactly right.
* Score: x = |S|, b = number of blank cells, B = 12·b·max(n,m); `L = 60·max(0, 2 - x/B)`; x = 0 -> 100.
  (b is the number of *all* blank cells, which for a feasible instance equals the number of traversable cells.)

## 15 – Prefix/suffix swap to the lexicographically smallest permutation
* The target is "the lexicographically smallest permutation reachable with <= 4n operations". For n <= 7 the checker
  computes it by an exact BFS (depth limit 4n); for n >= 8 it is the identity. All 10 tests have n = 1000; I verified with
  my own solver (`tools/sol15.cpp`) that the identity is reachable in ~1990 operations on every test, so the identity is the
  true target there. (The supplied reference solution for 15 is *wrong* on 8 of 10 tests: it leaves the last two
  elements swapped - its parity fix is incorrect - so I did not use it as evidence.)
* Validity: m integer with 0 <= m <= 4n, then m pairs with x>0, y>0, x+y<n; the final permutation must equal the target
  exactly, otherwise 0 (no partial credit for "almost sorted": the statement says you must reach the smallest permutation).
* Score: x = m; `L = 60·max(0,(4n-x)/(2n-1))`, reference a = 2n+1; m = 0 (valid only if already optimal) -> 100.

## 22 – A+B Problem (tree decomposition)
* The ring edges are recomputed from the input: leaves = vertices of tree degree 1, sorted, consecutive pairs plus the
  closing pair (a duplicate edge when there are only two leaves is harmless).
* Validity: 1 <= K <= 4N; each bag has 0..4 distinct elements in 1..N; K-1 edges must form a tree on K vertices (DSU: no
  self loop, no duplicate/cycle); every tree edge and ring edge must lie inside some bag (checked over all <=6 pairs per
  bag with a sorted-key lookup); every vertex occurs in >= 1 bag and its bags are connected (in a tree, a vertex set is
  connected iff #vertices - #induced edges = 1, computed exactly).
* Score: x = K, `L = 60·max(0,(5N-x)/(2N))`, a = 3N.  (Tested: reference solution gives K ≈ 2.5N, 60.18 points.)

## 6 – World Map
* Input has T scenarios (all tests have T = 1). Output per scenario in the statement's sample-grader format:
  `P`, then the `P` row lengths `Q[0..P-1]` (all must equal P, the map must be square), then P rows of P integers.
  The blank line of the format is just whitespace. The Q line is *required* (strict reading of the statement).
* Checks: 1 <= K <= 240, colours in 1..N, every country present, every listed adjacent pair realised by two adjacent cells,
  every pair of side-adjacent cells with different colours must be a listed pair.
* Score per scenario: x = K, `L = 60·max(0,(6 - x/N)/4.5)`, a = 1.5·N. Scenario score = 0 if invalid; file score = mean
  over scenarios (a malformed scenario also zeroes the rest, since the stream can no longer be parsed).

## 213 – Sequence Shift
* Output `x`, `m`, then `m` lines `l r d`. Validity: 1 <= x <= n (x = 0 is tolerated when m = 0, since the length is then
  irrelevant), 0 <= m <= 230n, r-l+1 = x, 1 <= l <= r <= n, d in {0,1}
  (0 = left shift: first element goes to the end; 1 = right shift: last goes to the front - checked against the statement's
  example). The final sequence must be sorted. x = 1 is allowed (no-op operations).
* Score: T = m, `P_low = 60·max(0,(230n-T)/(207n))`, a = 23n; T = 0 (sorted at the start, valid) -> 100.
* There is no solver for the big tests here (the supplied bubble-sort reference exceeds 230n on n = 1000); the checker was
  stress-tested with machine-generated max-size inputs/solutions (`tools/gen213.cpp`: 230k operations in ~20 ms).

## 225 – Set merging
* Each merge `u v` needs 1 <= u, v <= cnt' (current count) and g(S_u) < f(S_v) (min/max are tracked exactly, `u = v` is
  therefore impossible). Sets are disjoint unions, so a set is identified by an additive 2x64-bit random hash; the q
  requested sets are compared by hash with the interval hash of the permutation (collision probability ~2^-128 per
  comparison; fixed seed derived from the input).
* cnt_E must satisfy n <= cnt_E <= 2.2·10^6 and exactly cnt_E - n merges and q answer indices must follow.
* Score: `P_low = 100(1 - cnt_E/2.2e6)`, a = 880000 -> `60 + ln(a/cnt_E)` above 60 points. (Tested: reference solution has
  cnt_E ≈ 1.34M, ~38.9 points.)

## 145 – Number Loop Construction
* Input 0/1 only selects the digit alphabet (0..3 or 1..3). The output is validated against the template exactly:
  blank positions must be spaces, `?` positions an allowed digit, 12 lines. Leniencies: a line shorter than 12 chars is
  right-padded with spaces (trailing spaces may have been stripped), CR is ignored, trailing blank lines are ignored;
  a line longer than 12 characters, a missing line, or extra non-blank lines are errors (0 points).
* The number of loops is counted *exactly* (saturating at 6) with a frontier/plug DP over the 13x13 vertices with
  per-cell clue counters (`slither.h`). The DP was verified against brute-force cycle enumeration on grids up to 5x5
  (13 / 213 / 1049 / 9349 / 80626 / 1.2M loops). Worst case seen: ~2 s CPU for "all 2" clues (870k states). A guard
  (1.9M states) falls back to "c >= 6" if the frontier ever explodes (never happens on the patterns I tried).
* Points exactly as in the table: c=0 -> 0; c>=6 -> 1+9u; c=5 -> 10+10u; c=4 -> 20+10u; c=3 -> 30+10u; c=2 -> 40+10u;
  c=1 -> `50+50u` if <= 60 (i.e. u <= 0.2), else `min(100, 60+ln(44.8/E))` with E = 56(1-u); all ones with a unique
  solution -> 100.

## 210 – Military exercise (blue side)
The statement does not fix several simulator details; chosen semantics:
* Input is read as tokens (the sample file puts a fighter's `x y` and `G C` on two lines; the statement says one line).
  `x` = row, `y` = column; directions 0 up, 1 down, 2 left, 3 right.
* Commands are applied in file order within a frame; a line `OK` ends the frame. At most 15000 frames are used; output
  after that is ignored. Commands after the last `OK` (unterminated frame) are still applied (if < 15000 frames done).
* Malformed / unknown / infeasible lines are ignored (as the statement says), never an error.
* `move id dir`: needs fuel >= 1, target inside the map, not an undestroyed red base; costs 1 fuel; at most one successful
  move per fighter per frame (a second one is ignored). Fighters may share cells; destroyed red bases are passable.
* `fuel id n` / `missile id n`: n > 0, the fighter must stand on a blue base; transfers min(n, base supply, free capacity)
  (clamped, not rejected). Supplies deplete and are per base. No "landed" requirement and no limit per frame.
* `attack id dir c`: 0 <= c <= missiles carried, target = adjacent cell must hold an undestroyed red base; consumes exactly
  c missiles (even if more than needed); the base is destroyed once cumulative received >= d. Consequently a base with
  d = 0 (tests 2 and 3 contain some) is *not* destroyed at the start but is destroyed by any valid attack on it (c = 0 is
  accepted for that purpose). Several attacks per frame are allowed.
* Score: V = sum of values of destroyed bases, W = total red value; `P_low = 100V/W`; if > 60: `60 + ln(V/(0.6W))`
  (max 60.51 when V = W); W = 0 -> 0.

## 23 – A=B
* The input file is only `Tid`. The checker generates 17 strings `sSt` (literal capital `S` as separator, s,t over {a,b,c},
  total length L in {3,4,5,6,8,11,16,24,40,65,110,180,300,520,800,1000,1000}) deterministically from Tid: random,
  substring, near-miss, periodic, prefix/suffix, t longer than s, unary and "t = s" patterns; the expected answer is
  computed by `find`. (Roughly half of the strings are positive.)
* The contestant output is the A=B program. Parsing: blank lines are skipped, leading/trailing whitespace and CR of a
  line are stripped; each line needs exactly one `=`; string1 / string2 have 0..3 characters from `[A-Za-z0-9]`;
  the right side may start with `(return)` (then string2 follows). Any other character, > 3 characters, or > 1000
  instructions makes the whole program invalid -> 0 points.
* Execution: first instruction whose string1 occurs (empty string1 always matches, at position 0), leftmost occurrence
  replaced; `(return)` replaces the whole string and stops; no match -> the current string is the output. The result must
  be exactly `1` or `0`. The interpreter keeps an incremental index of all 1-3-grams so that up to 4·L² executions run in
  about a second; it was fuzzed against a naive interpreter (200k random programs, no mismatch).
* Limits are per string: executions <= 2·max(2L²,50) (the return instruction counts as an execution), string length at all
  times <= 2(2L+10); violating either, or a wrong answer, gives 0 for *that string only*.
* Score of one string: x = executions, C = max(2L²,50); `L(x) = 60·max(0,(2C-x)/C)`, a = C -> log band. The file score
  is the mean over the 17 strings. A CPU guard stops simulation at 8.5 s (remaining strings score 0) - only reachable by a
  pathological program.

## 112 – SphereSpread
* Input n; output `min_dist` followed by n lines `x y z`. Points must satisfy x²+y²+z² <= 1 + 1e-9; the claimed
  `min_dist` must match the recomputed minimum distance within 1e-6 (absolute-or-relative, i.e. `|c - a| <= 1e-6·max(1,a)`);
  otherwise 0. The score uses the *recomputed* distance X (not the claim).
* Reference R: computed offline by my own optimiser (`tools/opt112.cpp`: lattice (fcc/hcp) and random starts,
  L-BFGS on a soft-overlap energy + repeated inflation of the target distance, projection into the ball) with 2 seeds ×
  400 s per n; then made monotone: R(n) = max over n' >= n of the best distance found for n' (removing a point can never
  hurt), which also removes the noise between the neighbouring n in the 990..1000 range. R is the stored value in
  `checkers/112/ref/<case>.ref` (12 digits; e.g. n=123: 0.3985, n=527: 0.2320, n=1000: 0.18541, n=990: 0.18597). It is a
  good-but-not-proven-optimal packing:
  the two independent seeds per n agree within ~0.3 %, but I have no external best-known values to compare with, so the gap to
  the true optimum is unknown (probably below ~1 %). A contestant who matches R scores exactly 60; every 1 % shortfall costs
  0.6 points, every 1 % improvement adds only ~0.01 (logarithmic band). My own optimiser output scores 59.94-60.00 per case
  (below 60 only where the monotone envelope came from a larger n).
* Score: `L = 60·X/R`; if L > 60: `min(100, 60 + ln(X/R))`.

---------------------------------------------------------------------------------------------------------------------

## Tools and verification (all under `tools/`, not needed by the environment)
* `opt112.cpp`, `run112.sh`, `make_ref112.py`: reference computation for 112. `sol11.cpp`, `sol15.cpp`, `sol210.cpp`,
  `gen213.cpp`, `gen145.cpp`: small solvers / generators used to produce valid contestant outputs. `test_slither.cpp`: brute
  force cross-check of the loop counter. `fuzz23.cpp`: differential fuzz of the A=B interpreter. `selftest.sh`: compiles every
  checker with the official command line and runs it on locally produced outputs.
* Results of the self-test (points): 11 -> 64.2-64.4 on the 7 connected tests and 100 on the 3 disconnected ones with `-1`;
  15 -> 60.00x on all 10 (own solver, ~1990 ops); 22 -> 60.18 (supplied reference solution); 225 -> ~38.9 (supplied
  reference); 23 -> 61.4-62.3 (supplied reference program, 17/17 strings correct on every Tid); 112 -> 59.94-60.00 (own packings);
  210 -> the supplied reference gets 60.51 on test 1 and 0-6 elsewhere, my simple planner 1-39 on the other tests (so the rule
  set I implemented allows normal play); 6 -> the supplied reference is valid on 9 of 10 tests (K too large to score much);
  213 -> only test 1 has a valid answer from the supplied reference (63.8), the n = 1000 tests need a real solver.
* Robustness: every checker was run on empty, random-binary, 30 MB-of-tokens, 5 MB-single-token and 3M-line outputs: all end in
  well under a second (the 3M-line file takes 0.5 s in 210), use < 10 MB of memory and print `POINTS 0`.
* The supplied reference solutions are *not* all correct (15 leaves two elements swapped on 8/10 tests, 11 prints `-1`
  for feasible cases, 213 / 112 / 6 are weak); they were used only as format examples and as sources of valid outputs.

## Status
All 10 checkers exist and were exercised with valid, invalid and adversarial outputs. Known imperfections:
* 112: reference distances are heuristic (see above).
* 210 and 145: rules that the statements leave open are documented above; scores may differ slightly from another
  implementation of those rules.
* 11: "connected => solvable" is verified on the given tests only (the `-1` verdict is exact for them).
* 6: no solver for large valid outputs was written (the supplied reference is valid on 9 of 10 tests); validation logic was
  tested on the statement's examples and on hand-made invalid maps.
