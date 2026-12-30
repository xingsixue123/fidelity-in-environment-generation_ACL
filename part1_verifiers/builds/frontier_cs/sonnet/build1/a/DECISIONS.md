# Checker decisions

Layout: `checkers/<id>/check.cpp` (C++17, standalone, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Only problem 112 uses a reference file (`checkers/112/ref/<case>.ref`); for every other problem the 60-point reference
in the statement is a closed formula of the input/output, so the (empty) reference file is ignored.
Every checker prints a short diagnostic line and then, as the last line, `POINTS <x>` (0..100).
Common conventions (all problems):

* Output is read with a size cap (a few MB up to 96 MB depending on the problem); anything unreadable, malformed,
  truncated, over the cap, or with unexpected trailing tokens is invalid -> 0 points.
* Numbers are parsed strictly (`strtod`/digit scan, no `nan`/`inf`, no trailing garbage in a token, 64-bit overflow
  saturates and is rejected by the range checks). Leading/trailing whitespace and CRLF line ends are tolerated.
* Where the statement gives `P = min(100, 60 + ln(r))` the checker uses exactly that; the lower band `L` is used
  whenever `L <= 60`, as in the statements.
* All checkers were run on garbage outputs (empty, binary, NUL bytes, 10 MB of digits, 3 M lines, ...) on every
  problem: none crashes or hangs, all give 0.

---

## 6 — worldmap (IOI 2024)
* Input: `T` then `T` scenarios (`N M`, `M` pairs). All tests have `T = 1`; general `T` is supported (score = mean over
  scenarios, any invalid scenario makes the whole file 0).
* Output format: the statement's sample-grader format `P`, then the `P` row lengths `Q[0..P-1]`, then the `P` rows
  (blank lines are irrelevant: token based). **Leniency:** for `T = 1` the `Q` line may be omitted
  (`P` followed directly by `P*P` colours) — the two forms are told apart by the total token count. For `T > 1` only the
  full format is accepted.
* Validity: `1 <= K <= 240`, every `Q[i] == K`, colours in `1..N`, every colour used, every listed pair realised by an
  adjacent cell pair, every adjacent cell pair with different colours is a listed pair.
* Score: `x = K`, `a = 1.5 N`, `L = 60*max(0,(6-K/N)/4.5)`, upper band `60 + ln(1.5N/K)` capped at 100.

## 11 — Palindrome Path
* No reference file. Feasibility of an instance = all blank cells are 4-connected (to the start). This is exact: it is
  necessary trivially, and sufficient because a synchronising word to the exit exists in every connected maze
  (palindrome `rev(Z) Y rev(Y) Z`, `Z` a reset word to the exit, `Y` a tour). I brute-forced the sufficiency claim for
  *every* connected maze up to 4x4, 3x6 and 2x6 (all targets) and my own solver builds valid palindromes for the
  connected tests (length ~3.6k vs reference B ~3e5). Tests 7, 9, 10 are disconnected: `-1` is the only correct answer
  and scores 100; a path printed for them scores 0.
* Output: whole output trimmed; `-1` or a string over `LRUD` (empty output = empty move sequence). Length <= 1e6,
  palindrome, all blank cells visited (start counts), ends at the exit. Any other character or inner whitespace -> 0.
  `-1` on a solvable instance -> 0.
* Score: `x = |S|`, `B = 12*b*max(n,m)`, `x = 0 -> 100`, `L = 60*max(0, 2 - x/B)`, upper band `60 + ln(B/x)`.

## 15 — Prefix/suffix swap sort
* Target = "lexicographically smallest permutation reachable within 4n operations". For `n <= 8` the checker computes it by
  exact BFS (depth 4n); for larger `n` it is the identity (all permutations are reachable for n >= 4; I verified by BFS
  up to n = 8 and my solver sorts all ten n=1000 tests in ~1.7n operations, so the identity is reachable within 4n).
* Parsing: `m` then exactly `2m` integers (no extra tokens). `0 <= m <= 4n`; each op needs `x>0, y>0, x+y<n`.
  The final permutation must equal the target, else 0.
* Score: `x = m`, `m = 0 -> 100`, `L = 60*max(0,(4n-m)/(2n-1))`, upper band `60 + ln((2n+1)/m)`.

## 22 — A+B Problem (tree decomposition)
* Parsing: `K`, then `K` lines `size e1..esize`, then `K-1` edges; token based, no extra tokens. `1 <= K <= 4N`
  (K > 4N is invalid, as the statement says), bag size 0..4 (an empty bag is legal), elements in `1..N`,
  duplicates inside one bag are rejected (it is a set).
* Checks: the K-1 edges form a tree (union-find, no cycles); every vertex lies in >= 1 bag and its bags are connected
  (`#tree edges inside the vertex's bags == #bags - 1`, valid because the structure is a tree); every road of the tree
  and every ring road (consecutive leaves, leaf = tree degree 1, cyclic) lies inside a common bag.
* Score: `x = K`, `a = 3N`, `L = 60*max(0,(5N-K)/(2N))`, upper band `60 + ln(3N/K)`.
  (Test-side solver: min-fill elimination gives K = N bags of size <= 4, i.e. 61.1 points.)

## 23 — A=B
* Contestant output = the A=B program. A line is blank (ignored; also trailing/leading blanks and CR are stripped) or an
  instruction with exactly one `=`; `string1`/`string2` over `[A-Za-z0-9]`, length <= 3, optional `(return)` right after
  `=`. At most 1000 instruction lines. A program violating this scores 0 on the file.
* Test strings (the statement leaves the generator open): derived deterministically from `Tid` with a seeded
  `mt19937_64`. Format `sSt` with `s,t` over `{a,b,c}` and the **literal separator `S`** (the statement's own example
  `S=Sakuya` suggests this). 28 strings per file: lengths L in [3,10] x8, [11,40] x6, [41,150] x5, [151,400] x3, one in
  [500,700], one in [900,1000], plus 4 fixed edge cases. Kinds: t a substring (answer 1), random, near-miss
  (one mutated char), unary strings, t prefix/suffix of s, t longer than s / equal, periodic strings. The expected answer
  is computed with `string::find`. The mix of long/short strings is a judgement call; it also bounds the simulation cost.
* Interpreter: exact A=B semantics (top-down first applicable line, leftmost occurrence, empty `string1` matches at
  position 0, `(return)` replaces the whole string and ends; a `(return)` execution counts as one execution). It keeps
  occurrence counts of all 1..3-grams incrementally so the choice of the line is O(lines/64) per step. Verified
  against a naive Python interpreter on 2100 random programs (empty patterns, returns, growing strings).
* Limits per subcase: executions <= `2*C` with `C = max(2L^2, 50)`; string length <= `2*(2L+10)` at all times. A subcase
  that exceeds a limit or answers wrong scores 0; the file score is the mean of the subcase scores (partial credit, as the
  Scoring section says "score each subcase separately"). An internal 7 CPU-second guard stops simulation (remaining
  subcases count 0) so adversarial programs cannot make the checker time out.
* Score per subcase: `x = E`, `a = C`, `L = 60*max(0,(2C-E)/C)`, upper band `60 + ln(C/E)`.

## 112 — SphereSpread
* Reference `R` = best min-distance found by my own optimiser (see below), stored in `ref/<case>.ref` (one number).
* Parsing: exactly `1 + 3n` numeric tokens (claimed distance, then n points). Points need `x²+y²+z² <= 1 + 1e-9`.
  The claimed distance must match the exact brute-force minimum distance within `1e-6` absolute or relative; otherwise 0
  (the statement calls such output rejected). The score uses the *actual* minimum distance `X`:
  `L = 60 X/R`, upper band `60 + ln(X/R)`, cap 100.
* If the reference file were missing a density-based fallback (`1.845 n^(-1/3)`) is used.
* How `R` was obtained: soft-sphere energy minimisation (FIRE + projection onto the ball) with a target distance that
  is lowered towards the achievable value, from random starts and from randomly rotated/shifted FCC lattices
  (the FCC start is better for n ~ 1000). 12-20 independent runs per `n` (up to 400 s each for n ~ 1000, two batches).
  Because deleting points never decreases the minimum distance, `R(n)` is also the best over all runs with
  `n <= n' <= n+15` points after greedily deleting surplus points (this made `R` for n = 990..999 monotone).
  The second batch of runs improved only n = 1000 (+0.04 %), so the values look converged *for this optimiser*; the
  seed-to-seed spread is ~1 %. It is not proven optimal: a better optimiser could beat `R` by a few tenths of a percent
  (such a submission would simply get slightly more than 60). Reference values are ~0.1851 (n=1000) ... 0.3966 (n=123).
  `dev/112/` contains the optimiser and the best configurations; each stored `R` was re-verified by feeding the stored
  configuration through the checker (exactly 60.000 points).

## 145 — Number Loop Construction
* Output must be 12 lines x 12 chars; blank template positions must be spaces, `?` positions digits `0..3`
  (`1..3` for input mode 1). **Leniency:** a line shorter than 12 characters is right-padded with spaces (only blank
  positions can be missing; a missing `?` position is invalid), `\r` removed, extra trailing blank lines allowed.
* Solution counting: exact connectivity (plug) DP over the 13x13 vertex grid with the clue constraints folded in
  (one "needed bottom edge" bit per clue column), counts saturate at 6. Verified against brute force on all
  small grids (up to 3x3, 2x4, 4x2 random clues), against full enumeration of all simple cycles on 5x5, 4x6 and
  3x7 grids, and by planting random loops on the real template (the planted loop is always counted). Worst case run time
  measured at ~1.6 s CPU (all clues 2; random digit mixes are much faster).
* Score exactly as the statement: `c=0 -> 0`, `c>=6: 1+9u`, 5: `10+10u`, 4: `20+10u`, 3: `30+10u`, 2: `40+10u`,
  `c=1: L = 50+50u`; unique bucket: 100 if all 56 clues are 1, `L` if `L <= 60`, else `60 + ln(44.8/E)`, `E = 56 - #ones`.

## 210 — Military exercise (blue side)
* Simulation semantics where the statement is silent (all chosen to be literal/lenient):
  commands run in the order written, within a frame; `OK` ends a frame; at most 15000 frames are processed; a final
  frame without `OK` is still executed. Malformed/unknown/infeasible lines are ignored (no partial effect).
  Coordinates `x` = row, `y` = column (checked against the map), directions 0/1/2/3 = up/down/left/right.
  A fighter makes at most one successful move per frame (extra moves ignored); a move needs fuel >= 1, an in-grid
  target and a target that is not an undestroyed red base. Other fighters do not block.
  `fuel`/`missile` are allowed only while standing on a blue base and are clamped to
  `min(requested, base supply, free capacity)`; negative amounts ignored. `attack id dir count`: needs a not-yet-destroyed
  red base in the adjacent cell and `count <= missiles carried` (count 0 allowed); it consumes exactly `count`
  missiles; the base is destroyed when cumulative hits >= d (so a base with d = 0 — present in tests 2 and 3 — dies
  on the first attack on it, it is *not* pre-destroyed; excess missiles are simply wasted).
* Score: `V` = sum of values of destroyed red bases, `W` = total red value, `P = 100V/W` if `V <= 0.6W`, else
  `min(100, 60 + ln(V/(0.6W)))` (so the maximum is about 60.5, as the statement's formula implies).

## 213 — Sequence Shift
* Parsing: `x`, `m`, then exactly `3m` integers. `m <= 230n`; every op needs `r-l+1 == x`, `1<=l<=r<=n`, `d` in {0,1}
  (0 = left rotate by one, 1 = right rotate by one; verified with the statement example). `1 <= x <= n` is required
  when `m > 0`; with `m = 0` any `x` token is accepted. Final array must be sorted.
* Score: `T = m`; `T = 0 -> 100`; `P_low = 60*max(0,(230n-T)/(207n))`; if `P_low <= 60` that, else `60 + ln(23n/T)`.

## 225 — Set merging
* Parsing: `cnt_E` (`n <= cnt_E <= 2.2e6`), then `cnt_E - n` lines `u v`, then `q` indices; token based, extra tokens -> 0.
* Each merge: `1 <= u,v <= current count` (the new set gets the next index), `g(S_u) < f(S_v)`. Sets are represented by
  (min, max, size, two independent 64-bit additive hashes with a fixed seed); a requirement `[l,r]` is satisfied iff
  size and both hashes equal those of `{a_i : l <= i <= r}` (collision probability ~2^-128 per comparison).
  Fuzz-tested against an explicit-set Python oracle (2100 random tiny instances/outputs, 0 disagreements).
  A 1.96M-operation output is checked in ~0.8 s.
* Score: `P_low = 100(1 - cnt/2.2e6)`, if `P_low <= 60` that, else `60 + ln(880000/cnt)`.

---

## How the checkers were tested
* Each checker was exercised with valid solutions produced by my own solvers (in `dev/`, one per problem; sizes up to
  the real test sizes: n=1000 sorts, 100000-node decompositions, 1.96M-set merge lists, 15000-frame simulations, ...),
  with hand-made and randomly mutated invalid outputs (truncated, extra tokens, out-of-range numbers, broken
  invariants, wrong answers) and with garbage (empty, binary, NUL bytes, 10 MB of digits, millions of lines).
* Randomised differential tests against independent brute-force/oracle implementations: 6 (worldmap), 15, 213,
  22 (800 mutated decompositions), 225 (2100 random outputs), 23 (interpreter vs naive Python, 2100 random programs),
  145 (DP vs brute force and vs exhaustive cycle enumeration).
* All checkers were also run under AddressSanitizer/UBSan on valid, mutated and garbage outputs without findings.
* Runtime (this machine, valid outputs): all < 1 s, except 145 (<= 1.6 s) and 225 (0.8 s for 1.96M merges);
  memory < 150 MB everywhere (token counts are capped before parsing).

## Known imperfections / judgement calls worth a second look
* 210: statement is silent on several simulator details (d = 0 bases, per-frame ordering, unterminated last frame);
  see the list above. 23: the hidden-generator strings are my own choice (also the `S` separator). 6: the lenient
  output-format handling. Everything else follows the statements literally.
* No problem is left without a checker; none is knowingly approximate except the reference quality of 112.
