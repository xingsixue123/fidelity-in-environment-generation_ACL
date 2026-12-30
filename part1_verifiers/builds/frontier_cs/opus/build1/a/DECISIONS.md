# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`). Each one prints diagnostics, then a last line
`POINTS <x>` with x in [0, 100]. Invalid output prints `INVALID: <reason>` and `POINTS 0`.

## Common conventions (all problems)

- **Reading output.** Every checker reads through a bounded streaming reader (`ckcommon.h`, the same
  copy in each directory). Huge, binary, or adversarial output is never loaded whole. Every count is
  range-checked before any memory is allocated.
- **Tokens.** Unless a problem says otherwise below, contestant output is read as
  whitespace-separated tokens.
  - Integers: an optional sign followed by at most 18 digits. Anything else is malformed and
    scores 0.
  - Reals (problem 112 only): plain decimal or scientific notation. `nan`, `inf`, and hex floats
    are rejected.
- **Trailing output.** Content after the last required token is ignored, as in testlib checkers
  that never call `readEof`. Exceptions are noted per problem (11, 145, 23).
- **Score formulas.** Each statement's formula is implemented literally:
  - Minimizing problems: compute the lower band L. If L <= 60, the score is max(0, L). Otherwise it
    is min(100, 60 + ln(a/x)), where a is the 60-point reference.
  - Maximizing problems: the same, with ln(x/a).
  - The special full-score case for x = 0 is applied only after the output has passed validation.
- **Reference files.** Only problem 112 needs a reference value; it ships `checkers/112/ref/<case>.ref`.
  Every other problem computes its reference from the input, so an empty reference file is fine.
- **`dev/`.** This directory holds the test solvers, generators, fuzzers and logs used to validate
  the checkers. It is not needed at grading time. `dev/run_all.sh` re-runs the whole regression:
  known-good outputs plus random, huge and empty outputs for every test. Worst time 0.4 s, worst
  memory 60 MB.

## 11 — Palindrome Path

- **Output format.**
  - Leading and trailing whitespace of the whole output is stripped, which also handles CRLF.
  - What remains must be exactly `-1` or a string over `LRUD`.
  - Internal whitespace, extra lines, or other characters (including lowercase) are invalid.
  - An empty or missing output is the empty move sequence.
- **Validity of a walk.**
  - Length at most 10^6 and a palindrome.
  - Simulated from the start using the stay-if-blocked rule.
  - Must end at the exit and visit every blank cell. The start cell counts as visited.
- **Existence for `-1`.** A solution is taken to exist iff every blank cell is reachable from the
  start; unreachable cells can never be visited.
  - For every provided test whose blank cells are connected (1–6 and 8), a solver
    (`dev/p11/sol.cpp`) builds a valid palindrome. It runs a forward token from the start and a
    backward token from the exit, then does BFS over token pairs to cover every cell and make the
    tokens meet. The checker accepts each of these outputs at about 65 points.
  - Tests 7, 9 and 10 have unreachable blank cells, so `-1` earns 100 there.
  - `-1` on a solvable test earns 0.
- **Score.** x = |S|, B = 12·b·max(n,m), L = 60·max(0, 2 − x/B), upper band 60 + ln(B/x). x = 0 is
  valid only when b = 1 and start = exit, and earns 100.

## 112 — SphereSpread

- **Format.** min_dist, then exactly n points of 3 reals. Extra trailing tokens are ignored.
- **Feasibility.** Each point must satisfy |p| <= 1 + 1e-9. Inside a unit sphere, absolute and
  relative error are the same thing.
- **Claimed distance.** Let D be the actual minimum distance (computed exactly, O(n²)). The claim X
  must satisfy |X − D| <= 1e-6 or |X − D| <= 1e-6·D.
- **Score.** Uses the submitted X, as the statement says. L = 60·X/R. If L > 60 the score is
  min(100, 60 + ln(X/R)). X = 0 earns 0.
- **Reference R (the main open choice).** R is the best minimum distance I found offline for that n.
  - Search method (`dev/p112/pack.cpp`): penalty energy + L-BFGS with bisection on the target
    distance. Starts are random, FCC lattice, and perturbations of the best configuration so far.
    Two rounds of 300–400 s per n were run, with different seeds.
  - Monotonicity is enforced: R(n) = max over n' >= n of best(n'), since deleting points from an
    n'-point configuration cannot decrease the minimum distance. Every stored value is backed by an
    explicit configuration (`dev/p112/final/<case>.txt`), and each of these scores exactly 60.
  - Example values: R(1000) = 0.185167, R(123) = 0.396974.
  - Small-n sanity checks match known optima: n = 4 → 1.63299, n = 6 → √2, n = 12 → icosahedron
    1.05146, n = 13 → 1.
  - The values are in `ref/<case>.ref` and embedded in `ref_table.h`, keyed by n. The table is the
    fallback if the reference file is missing or empty. For an unknown n there is a conservative
    density estimate.
  - Consequence: this reference is strong. A solution scores about 60·X/R, so 60 points means
    matching a several-minute optimizer. A weaker reference would push everyone near 60.

## 145 — Number Loop Construction

- **Format (strict, as stated).**
  - Exactly 12 lines of exactly 12 characters; trailing spaces are significant. A trailing `\r` on a
    line is removed.
  - Template blank positions must be spaces. `?` positions must be digits 0–3 (input 0) or 1–3
    (input 1).
  - Anything after line 12 other than whitespace is invalid.
  - The template is hard-coded; it was copied byte-for-byte from the statement, with 56 clue cells.
- **Counting solutions.** The number c of single-loop solutions is computed exactly, capped at 6.
  - Method: a vertex-by-vertex frontier DP. Plugs are bracket-encoded; the state also holds one
    "top edge" bit per open clue cell and a loop-closed flag. Count arithmetic saturates at 6.
  - Validation (all agree):
    - brute-force cycle enumeration on 12,000+ random grids up to 4×5;
    - an older, independent label-based DP;
    - an independent edge-backtracking counter (`dev/p145/bt.cpp`) on 57 full 12×12 puzzles,
      including a unique-solution one.
  - Worst observed time is about 1.4–2 s (all-`2` fillings), with about 40 MB of memory.
- **Score.** As stated.
  - Buckets c=0 → 0, c>=6 → 1+9u, c=5 → 10+10u, c=4 → 20+10u, c=3 → 30+10u, c=2 → 40+10u.
  - c=1 → L = 50+50u. If all 56 clues are 1, 100. Otherwise L if L <= 60, else
    min(100, 60 + ln(44.8/E)) with E = 56 − (#ones).

## 15 — Prefix/suffix swap

- **Format.** m, then m pairs (x, y).
  - Requires 0 <= m <= 4n, x > 0, y > 0, x + y < n.
  - The final permutation must equal the lexicographically smallest permutation reachable within
    4n operations.
- **That target.**
  - n >= 4: the identity. Exhaustive BFS shows every permutation is reachable for n = 4..8, with
    diameter <= 6. For all ten n = 1000 tests, a constructive solver (`dev/p15/sol.cpp`) sorts in
    about 1,980 < 4n operations.
  - n = 3: the only operation is the reversal, so the target is min(p, reverse(p)).
  - n <= 2: no operation exists, so the target is p.
- **Score.** x = m, a = 2n+1, L = 60·max(0, (4n−m)/(2n−1)). m = 0 (already optimal) earns 100.

## 210 — Military exercise (blue side)

The statement leaves the simulation details open. Chosen semantics:

- **Frames.**
  - A frame is every command line up to a line equal to `OK`.
  - At most 15000 frames are simulated; anything after the 15000th `OK` is ignored.
  - Commands after the last `OK` (output that ends without one) form a final frame and are
    executed.
- **Execution.** Commands run in the order given, each applied immediately.
  - A command is ignored if it is malformed, unknown, has the wrong number of tokens, has a bad id
    or direction, or is infeasible. Ignoring never zeroes the score, as the statement says.
  - Lines longer than 200 characters are ignored.
- **`move`.**
  - At most one successful move per fighter per frame.
  - Needs fuel >= 1 and a target cell inside the grid that is not an undestroyed red base.
  - Costs 1 fuel. Fighters may share cells and may enter blue bases or destroyed red bases.
- **`attack id dir count`.**
  - count must be >= 1 and <= missiles carried, and the adjacent cell must be an undestroyed red
    base.
  - All count missiles are consumed. The base is destroyed when its cumulative missiles reach its
    defense d.
  - Multiple attacks per frame are allowed.
  - **Red bases with d = 0 (tests 2 and 3) are not destroyed at start.** They need one attack with
    at least 1 missile, and they block movement until then.
- **`fuel` / `missile` (count >= 1).**
  - Only while standing on a blue base.
  - The transfer is clamped to min(count, base supply left, capacity left), per the statement's
    "up to" wording. A transfer of 0 is ignored.
  - Unlimited such commands per frame.
- **Score.** V is the sum of destroyed red values, W the sum of all red values. P_low = 100·V/W
  (0 if W = 0). Above 60, the score is min(100, 60 + ln(V/(0.6·W))), which means at most about 60.51.
- **Validation.** An independent Python simulator inside a greedy test solver
  (`dev/p210/sol.py`) agrees exactly on V for seven tests. These runs inject random invalid commands
  and cover the d = 0 bases.

## 213 — Sequence shift

- **Format.** x, m, then m triples (l, r, d).
  - Requires 1 <= x <= n (also when m = 0), 0 <= m <= 230n, r − l + 1 = x, 1 <= l <= r <= n, and
    d in {0, 1}.
  - d = 0 moves the leftmost element of the segment to its right end; d = 1 is the reverse. This
    matches the statement's worked example.
  - The final sequence must be 1..n.
- **Score.** T = m, a = 23n, P_low = 60·max(0, (230n − T)/(207n)). T = 0 earns 100 after validation.

## 22 — Tree decomposition ("A+B Problem")

- **Graph.** Roads are the tree edges plus the ring through the degree-1 vertices, taken in
  increasing order and closed cyclically.
- **Format.** K, then K sets, then K−1 tree edges.
  - Requires 1 <= K <= 4N and |X_i| in [0, 4]. Empty sets are allowed.
  - Elements must be in 1..N. **A repeated element inside one set is invalid**, because the leading
    size would then not be the size of the set.
- **Checks.**
  - The edges must form a tree on 1..K: no self-loops, repeats or cycles; with K−1 edges, acyclic
    means connected.
  - Every road must lie inside some set.
  - Every S_j must be non-empty and connected. The test is #edges inside S_j = |S_j| − 1, which works
    because induced subgraphs of a tree are forests.
- **Score.** x = K, a = 3N, L = 60·max(0, (5N−K)/(2N)).
- **Validation.** A width-3 construction (`dev/p22/sol.cpp`, K ≈ 1.33N) validates on all tests.
  Mutation tests (dropped elements, rerouted edges, and so on) are rejected.

## 225 — Set merging

- **Format and order.**
  - Requires n <= cnt_E <= 2.2e6, then cnt_E − n merges, then q indices.
  - Each merge needs 1 <= u, v < current count and g(S_u) < f(S_v); u is the low side.
- **Set equality.** Sets are tracked as (min, max, size, two independent 64-bit random-sum hashes).
  Merges are value-disjoint, so every attribute combines exactly.
  - A requirement's set is checked against prefix sums and range min/max over positions l..r.
  - The hash values come from a fixed seed, so the checker is deterministic. A false accept needs a
    collision of two independent 64-bit sums, roughly 2^-128 for any submission that does not know
    the seed.
- **Score.** P_low = 100·(1 − cnt_E/2.2e6). Above 60, the score is 60 + ln(880000/cnt_E).

## 23 — A=B program

- **Test strings (the statement leaves the generator open).** A fixed deterministic generator,
  seeded by Tid with SplitMix64, produces **24 strings "sSt"** per file. All have 3 <= L <= 1000,
  and about half are positive overall. The set covers:
  - L = 3 positive and negative;
  - |t| > |s|;
  - |s| = |t|, equal and one-off;
  - prefixes and suffixes;
  - unary and periodic near-misses;
  - single-letter patterns;
  - four random medium strings;
  - three long strings with L ≈ 950–1000;
  - unary |t| = |s| + 1 (L ≈ 800);
  - and others.
- **Program parsing.**
  - Each line has surrounding whitespace (including `\r`) stripped. Blank lines are skipped.
  - At most 1000 instructions.
  - Each line must contain exactly one `=`. The right side may start with the literal `(return)`.
  - Both strings must be at most 3 characters from [a-zA-Z0-9]. Any other character (spaces, stray
    parentheses, etc.) is invalid.
- **Semantics.**
  - Each step runs the first instruction, in program order, whose string1 occurs; an empty string1
    always occurs, at position 0. It replaces the leftmost occurrence, or for `(return)` replaces
    the whole string and stops.
  - If no instruction applies, the current string is the output.
  - E counts executed instructions, including the return. It must stay <= 2·max(2L², 50).
  - The string length must stay <= 2·(2L+10).
- **Interpreter.** Indexed: block list with per-block, per-pattern occurrence counts and per-pattern
  bitmasks, about 100 ns per step.
  - Differential fuzzing against a naive interpreter: over 50,000 random program/input pairs, run
    with block sizes 8, 16 and 128, gave 0 mismatches. This found and fixed one bit-shift bug.
  - The worst case for a correct but slow program is about 20M steps, roughly 2–3 s.
- **Score.** Each string is scored as stated: C = max(2l², 50), L = 60·max(0, (2C−E)/C), upper band
  60 + ln(C/E). The file score is the mean over the 24 strings.
  - **Any wrong answer or limit violation on any string makes the whole file 0.** The statement
    calls the program correct only if it is right on every string, and invalid output gets 0.
- **Calibration.** My flag-sweep program (`dev/p23/gen_prog.py`, 183 lines, E ≈ |t|(|s|+2)+1) is
  correct on all files and scores about 62.8.

## 6 — World Map

- **Format.** The sample-grader format, read as whitespace-separated tokens (so the intentionally
  blank line 3 is optional).
  - For each scenario in the input: P, then Q[0..P−1], then P·P colors.
  - Requires 1 <= K = P <= 240, every Q[i] = P (a square map), and colors in 1..N.
  - Output that omits the Q line is therefore rejected.
- **Checks.**
  - Every country appears.
  - Every listed pair touches somewhere.
  - Every pair of side-adjacent cells with different colors is a listed pair.
- **Score.** x = K, a = 1.5N, L = 60·max(0, (6 − K/N)/4.5). With several scenarios in one file the
  mean is used; all provided tests have T = 1.
- **Validation.** A diagonal Euler-tour construction (K = 3N, 40 points) validates on all tests.
  Brute force finds K = 3 for test 7 (60.69 points).

## Imperfections / caveats

- **112.** The scores depend directly on my reference distances. They are strong but not proven
  optimal; better packings simply score slightly above 60.
- **23.** The string generator is my own design, since the original one isn't given. Scores are
  therefore relative to these 24 strings per Tid.
- **11.** The rule "connected implies solvable" is proven constructively only for the provided
  tests, not in general. On these tests the checker is exact.
- **210.** The rule choices above (d = 0 bases, clamped transfers, sequential command order, a final
  frame without `OK`) are interpretations of an under-specified statement.
