# Checker decisions

Every problem has `checkers/<id>/check.cpp` (C++17). Each directory also holds a copy of the shared
header `common.h` (master copy: `tools/common.h`; `tools/build.sh` re-copies it and compiles all checkers).
Reference files exist for 11, 112 and 23 (`checkers/<id>/ref/<case>.ref`). The other checkers ignore the
reference argument.

## Conventions shared by all checkers

* Output: one explanatory line (`OK ...` or `INVALID: <reason>`), then `POINTS x` as the last line, x in [0, 100].
  Exit code 0. Any invalid or infeasible output gets 0 points.
* The contestant output is read as a stream with bounded buffers. Huge, binary or malformed output cannot
  crash the checker or run it out of memory, and reading stops once everything needed has been read.
* Integers must be plain decimal tokens (optional sign) that fit in 64 bits. Reals (problem 112) must be
  finite decimal or scientific tokens. `nan`, `inf` and hex floats are rejected.
* Token-based formats (6, 15, 22, 112, 213, 225): whitespace and line breaks between tokens are free.
  Anything after the last token the checker needs is ignored. Line-based formats (11, 23, 145, 210) are
  described per problem. A trailing `\r` is always tolerated.
* The drifted rule `P = L` if `L <= 60`, else `min(100, 60 + ln r)` is implemented literally (`bandScore`).
  In every problem, L > 60 holds exactly when r > 1, so the two branches meet at 60. A guard clamps
  floating-point rounding at the boundary.
* The "x = 0 → 100" branches are implemented as written, even where x = 0 cannot occur
  (e.g. 23, 225, 6, 22).

## 11 — Palindrome Path
* **Solvability** (needed for "-1"): a solution exists iff all blank cells are 4-connected. Necessity is
  obvious. Sufficiency was established constructively for every official test by `tools/solve11.cpp`, which
  produces a verified palindrome. It runs the first half A forward from the start and "backwards" from the
  exit (preimages under the same letters), tours all cells with the backward token, then joins the two by BFS
  on pairs of positions. Verdict: tests 1–6 and 8 are solvable, tests 7, 9 and 10 are not (disconnected).
  `ref/<case>.ref` stores the verdict (1/0). The checker uses it, and falls back to the connectivity test if
  the file is missing.
* Output: after trimming surrounding whitespace, the whole output must be the single token `-1` or a
  string over `{L,R,U,D}` of length at most 10^6. Empty or whitespace-only output means the empty move
  string. Internal whitespace, a second token, or any other character makes the output invalid.
* `-1` on an unsolvable test gets 100 ("valid impossibility certificate"). `-1` on a solvable test gets 0.
  A move string on an unsolvable test gets 0.
* Valid string: palindrome, all blank cells visited (the start counts as visited), ends at the exit.
  Blocked or out-of-grid moves leave the position unchanged. Score: x = |S|, B = 12·b·max(n,m),
  L = 60·max(0, 2 − x/B), r = B/x; x = 0 gives 100.

## 112 — SphereSpread
* Feasibility: every point must satisfy |p| ≤ 1 + 1e-9. The claimed `min_dist` X must satisfy
  |X − D| ≤ 1e-6·max(1, D), where D is the exact minimum pairwise distance (O(n²) over all pairs).
* As the statement says, the objective is the *claimed* X (already within tolerance of D). L = 60·X/R, r = X/R.
  X ≤ 0 gives 0. There is no special award for zero.
* **Reference R** (`ref/<case>.ref`, one real): the best minimum distance found by our own offline optimizer
  `tools/opt112.cpp`. It minimises the penalty energy Σ max(0, d − |pi − pj|)² + 10·Σ max(0, |pi| − 1)²
  with L-BFGS and a cell grid, raising the target d after each successful relaxation. It restarts from
  random and FCC-lattice starts, then basin-hops (perturbs the best configuration and re-relaxes).
  We ran it twice (150 s and 600 s per n, wall clock on a loaded machine). Then, for each n, we also took
  every configuration found for any n′ with n ≤ n′ ≤ n + 12 and greedily deleted points from the closest pairs, which
  makes R non-increasing in n. R is the best of all these. The values are listed at the end of this file.
  They are strong but not proven optimal: a submission that beats them gets slightly more than 60 (log band).
* If a ref file is missing, the checker falls back to a crude density estimate of R (packing density 0.64,
  optimistic for small n). This is not used for the official tests.

## 145 — Number Loop Construction
* Format, strictly as stated ("Trailing spaces are significant"): the first 12 lines must each have exactly
  12 characters (a trailing `\r` is removed first). Template blanks must be spaces. `?` positions must hold
  a digit from {0,1,2,3} (input 0) or {1,2,3} (input 1). After the 12 lines only whitespace may follow.
* The number of valid solutions c (exactly one non-empty loop, every vertex of degree 0 or 2, every clue
  satisfied) is computed exactly by a frontier DP over the 13×13 vertices. Connectivity uses bracket
  encoding, there is one bit per clue column for the horizontal edge above, and a "loop closed" flag
  forbids further edges. Counts saturate at 6. The counter was checked against brute-force cycle
  enumeration on random small boards (W ≤ 5). On random loop-derived 12×12 puzzles it never reported 0.
  The slowest filling found (all clues 2) takes 0.8 s (about 3.5 s on a heavily loaded machine).
* Scoring exactly as the buckets say, with u = (#clues equal to 1)/56. For c = 1: E = 56 − #ones; E = 0
  gives 100. Otherwise P = L = 50 + 50u if L ≤ 60, else min(100, 60 + ln(44.8/E)).

## 15 — Prefix/suffix swap
* Target permutation: the lexicographically smallest permutation reachable with at most 4n operations.
  For n ≤ 8 the checker computes it exactly by BFS (for n = 3 it is min(p, p with p1 and p3 swapped)).
  For n ≥ 4 every permutation can be sorted (BFS over all permutations for n = 4..9 needs at most
  7 operations). For the official tests (all n = 1000), our constructive solver sorts each of them in
  about 1990 ≤ 4n operations. So for n > 8 the target is the identity.
* Output: m with 0 ≤ m ≤ 4n, then m pairs with x > 0, y > 0, x + y < n. The final permutation must equal
  the target. Score: x = m; m = 0 gives 100; L = 60·max(0, (4n − m)/(2n − 1)), r = (2n + 1)/m.

## 210 — Fighter scheduling (blue side)
Simulation choices the statement leaves open:
* Lines are processed in order. A line that is exactly `OK` (after trimming) ends the current frame. At most
  15000 frames are simulated. Lines after the 15000th `OK` are ignored. Commands after the last `OK`
  (an unterminated final frame) are executed if fewer than 15000 frames have ended.
* Commands need exactly the stated number of tokens: `move id dir`, `attack id dir count`,
  `fuel id count`, `missile id count`. Keywords are lowercase. Integers are strict. Anything else
  (unknown command, wrong token count, id ∉ [0,k), dir ∉ [0,3], lines over 256 characters) is ignored, as
  the statement requires. It never zeroes the score.
* `move`: at most one successful move per fighter per frame (later move commands for the same fighter in
  that frame are ignored). It needs fuel ≥ 1, the target inside the grid, and the target not an undestroyed
  red base. Destroyed red bases are passable. Fighters may share cells. A successful move costs 1 fuel.
* `attack`: needs 1 ≤ count ≤ missiles carried, and the adjacent target cell must hold an undestroyed red
  base. The missiles are consumed, and the base is destroyed once its cumulative received missiles reach
  d. A red base with d = 0 (tests 2 and 3) is **not** destroyed initially; any successful attack (≥ 1 missile)
  destroys it. Missiles beyond d are wasted. Several attacks per frame are allowed (the statement limits
  only moves).
* `fuel` / `missile`: allowed only while the fighter stands on a blue base cell (with a base record), in any
  order relative to its move in that frame. The amount transferred is **clipped** to
  min(count, remaining base supply, remaining capacity) ("up to remaining base supply and tank capacity").
  count ≤ 0, or nothing transferable, means the command is ignored.
* Score: V = total value of destroyed red bases, W = total value of all red bases.
  P_low = 100·V/W; if P_low > 60, P = min(100, 60 + ln(V/(0.6W))). W = 0 would give 0 (no test has
  W = 0). Note that the maximum possible score is 60 + ln(1/0.6) ≈ 60.51.

## 213 — Sequence Shift
* Output: x with 1 ≤ x ≤ n (required even when m = 0), m with 0 ≤ m ≤ 230n, then m triples (l, r, d) with
  1 ≤ l ≤ r ≤ n, r − l + 1 = x and d ∈ {0,1} (0 = left shift, 1 = right shift). The final sequence must
  be 1..n.
* Score: T = m; T = 0 gives 100 (after validation). P_low = 60·max(0, (230n − T)/(207n)), r = 23n/T.

## 22 — Tree decomposition (A+B Problem)
* Graph: the given tree, plus ring edges between consecutive degree-1 vertices (sorted by number) and from
  the last back to the first. Vertex 1 is never a leaf (guaranteed). Road weights are irrelevant to validity
  (the input does not even contain them).
* Output: K with 1 ≤ K ≤ 4N, then K bags `s e1..es` with 0 ≤ s ≤ 4 (empty bags allowed) and distinct
  elements in [1, N] (a repeated element is invalid), then K − 1 edges between distinct bag indices. The
  edges must form a tree (no cycles; K − 1 edges then imply connectivity). Every vertex must lie in some bag.
  Every road must lie in some bag. For every vertex j, the bags containing j must be connected (checked as
  #edges inside S_j = |S_j| − 1).
* Score: x = K; L = 60·max(0, (5N − K)/(2N)), r = 3N/K.

## 225 — Set merging
* Output: cnt_E with n ≤ cnt_E ≤ 2.2·10^6, then cnt_E − n merges u v (1 ≤ u, v < id of the new set)
  with g(S_u) < f(S_v), then q indices k_i in [1, cnt_E].
* Sets are never stored explicitly. Merges only join value-separated (hence disjoint) sets, so each set is
  represented by (min, max, size, two independent random 64-bit sum hashes). A requirement is met iff all
  five match the values for {a_l..a_r}: prefix sums for the hashes and a sparse table for min/max.
  The random keys use a fixed seed mixed with the input.
* Score: P_low = 100·(1 − cnt_E/2.2e6); if P_low > 60, P = min(100, 60 + ln(880000/cnt_E)).

## 23 — A=B
* **Test strings**: the statement says the checker generates input strings from Tid. We wrote our own
  deterministic generator `tools/gen23.py` (seeded by Tid). Its output is stored in `ref/<case>.ref`
  (10 strings per file). Lengths come in bands 3–8, 3–8, 9–30, 9–30, 31–200, 31–200, 201–600, 601–1000,
  601–1000 and 900–1000. Each file has 5 positive and 5 negative cases. They mix alphabets ({a,b,c}, {a,b},
  skewed), |t| from 1 to almost |s|, near-miss negatives (one character changed), and negatives with |t| > |s|.
* Program parsing (line-based): surrounding spaces, tabs and `\r` are trimmed, and blank lines are ignored.
  Every other line must contain exactly one `=`. A right side starting with `(return)` (immediately after
  the `=`) is a return instruction. Both strings must have length ≤ 3 over [a-zA-Z0-9]. At most 1000
  instructions.
* Semantics: the first instruction whose left side occurs is executed, at its leftmost occurrence; an empty
  left side matches at position 0. A return replaces the whole string and stops. E counts every executed
  instruction, including the return. The limits are E ≤ 2·max(2L², 50) and a string length ≤ 2(2L + 10)
  after every replacement. When no instruction applies, the current string is the output, and it must equal
  exactly `1` or `0`.
* **All-or-nothing correctness**: the statement calls the program correct only if it is right on every
  generated string. So a wrong answer or a violated limit on any subcase scores 0 for the whole file.
  Otherwise every subcase is scored separately (C = max(2l², 50), L = 60·max(0, (2C − E)/C), r = C/E),
  and the file score is their mean.
* The simulator matches a naive Python simulator on 4500 random program/string pairs (results, step counts,
  step-limit and length-limit failures). A 4·10^6-step run at L = 1000 takes about 0.2 s.

## 6 — World Map
* Output follows the sample-grader format for each of the T scenarios (T = 1 in all tests): P, then
  Q[0..P−1], then the P rows, read as tokens (the blank line is irrelevant). Required: 1 ≤ P ≤ 240 and every
  Q[i] = P (square map). Colours must be in [1, N] and every colour must appear. Every pair of side-adjacent
  cells with different colours must be an adjacent country pair, and every listed pair must occur somewhere.
* Score: x = K = P; L = 60·max(0, (6 − K/N)/4.5), r = 1.5N/K. With several scenarios, any invalid scenario
  makes the file 0, otherwise the scenario scores are averaged.

## Testing summary
* 23: an independent A=B substring program (`tools/testing/ab23/substring.ab`, 277 instructions) passes all
  16 files (63.0–64.5 points, at most 0.05 s each). It also matched the expected answers on every input with
  L ≤ 13 and on thousands of adversarial long inputs, so the checker and the generated answers agree.
* Helper scripts in `tools/testing/` were run from a scratch directory containing `P` (a link to the problem
  directory) and `bin/` (the compiled checkers); adjust the paths to rerun them.
Every checker was run on valid outputs from our own solvers or planners (on the official inputs where
practical), on hand-made boundary cases, and on corrupted, truncated, empty or garbage outputs.

## Known limitations / where a checker may differ from an official one
* **112**: R comes from our own optimizer. It is a strong heuristic result, not a proven optimum. Every
  score on this problem scales with it (60·X/R below the reference).
* **23**: the official generator for the test strings is unknown, so the strings are ours (`tools/gen23.py`).
  Per-subcase scores depend on E/C and therefore on this distribution. All-or-nothing correctness is our
  reading of the statement.
* **210**: several simulation details are unspecified (clipping of fuel/missile requests, d = 0 bases,
  unterminated last frame, multiple attacks per frame). Our choices are listed above. A different official
  simulator could score some plans differently.
* **15**: for n > 8 the target is taken to be the identity. This is verified for n ≤ 9 exhaustively and for
  the official n = 1000 inputs constructively, not proven in general.
* **11**: "connected ⇔ solvable" is proven for the official tests (constructively) and stored in the ref
  files. It is not proven for arbitrary inputs, where the checker falls back to the connectivity rule.
* **225**: set equality is checked by hashing (size, min, max and two 64-bit random sums). A false accept
  is possible in principle, but its probability is negligible.

## Reproduction
* `tools/build.sh` copies `tools/common.h` into every checker directory and compiles all checkers.
* `tools/gen23.py <input> <ref>` regenerates `checkers/23/ref/*.ref`.
* `tools/solve11.cpp` decides and constructs problem 11 solutions (source of `checkers/11/ref`).
* `tools/opt112.cpp`, `tools/testing/reduce112.cpp` and `tools/testing/post112.py` produced `checkers/112/ref`.
* `tools/testing/` holds the test solutions, planners and fuzzers used to exercise the checkers
  (15, 22, 6, 210, 213, 225 solvers or generators; 145 brute force and random loops; 23 simulator fuzzer).

## Appendix: problem 112 reference distances R (`checkers/112/ref/<case>.ref`)

| case | n | R |
|---|---|---|
| 1 | 1000 | 0.185299289815039 |
| 2 | 999 | 0.185411318295771 |
| 3 | 998 | 0.185638307633763 |
| 4 | 997 | 0.185638400705679 |
| 5 | 996 | 0.185740012915704 |
| 6 | 995 | 0.185791766601217 |
| 7 | 994 | 0.185924505430876 |
| 8 | 993 | 0.185924505431530 |
| 9 | 992 | 0.185979980005856 |
| 10 | 991 | 0.186051948746166 |
| 11 | 990 | 0.186182197509928 |
| 12 | 123 | 0.398106570968919 |
| 13 | 234 | 0.312486494096912 |
| 14 | 345 | 0.271296042816840 |
| 15 | 456 | 0.244327466067039 |
| 16 | 567 | 0.226352498615641 |
| 17 | 678 | 0.212105280151304 |
| 18 | 789 | 0.201444129920318 |
| 19 | 890 | 0.193357464015659 |
| 20 | 527 | 0.232216681112317 |
