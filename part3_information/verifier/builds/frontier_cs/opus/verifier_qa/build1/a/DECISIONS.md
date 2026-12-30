# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Each directory contains a copy of the shared header `checklib.h` (master copy in `common/`). Problems 23 and 145
also have a second header (`gen23.h`, `loopcount.h`).

## Common behaviour (all problems)

- The last stdout line is always `POINTS x` with x in [0, 100] (six decimals). Invalid output prints an `INVALID: <reason>`
  line followed by `POINTS 0`. Valid output prints `OK ...` diagnostics followed by the points.
- Points are on the 0–100 scale the environment asks for. Some statements say "the checker reports P/100", but the
  task explicitly requires `POINTS x` with x in [0, 100], so I did not divide.
- **Grader failures** (unreadable or malformed test input, or a missing or non-positive reference for problem 112):
  the checker prints `GRADER FAILURE: ...` on stdout and stderr, prints **no** POINTS line, and exits with code 3.
  Per owner answer 15, these cases are not contestant zeros.
- **Owner question 12 (huge outputs; the owner left this to me):** every checker streams its output and stops at the
  first fatal error, so a large invalid output is rejected quickly. There is also one deterministic hard limit:
  **an output file larger than 256 MiB scores 0** ("output larger than 256 MiB"). It is checked with `stat`, and
  problem 210 also checks it while streaming. Under this limit the result never depends on machine speed. It is about
  7× the largest legitimate output: 225 with 2.2 M merge lines is about 35 MB. I rejected scoring a prefix, because
  the prefix that gets read would depend on timing. Problem 23 reads at most 1 MiB, because a valid A=B program is at
  most about 17 KB.
- **Token-based problems** (6, 15, 22, 112, 213, 225), per owner answer 9: any whitespace (spaces, tabs, CR, LF, in any
  amount) separates tokens, and line breaks need not follow the stated layout. Any non-whitespace after a complete answer
  is invalid. A truncated answer is invalid.
- **Integers** must be an optional sign followed by digits. `1.0`, `0x1`, and values outside the allowed range are
  invalid. **Reals** (problem 112) must be decimal numbers with an optional fraction and exponent. `nan`, `inf` and hex
  floats are invalid.
- **Score formulas** follow the statements literally. For a minimised objective x with reference a and lower band
  L(x): x = 0 gives 100; L(x) <= 60 gives max(0, L(x)); otherwise min(100, 60 + ln(a/x)). Maximised objectives use
  ln(x/a). The bands meet exactly at x = a, so float rounding at the boundary cannot create a jump.
- **Reference values** (owner answer 15) are computed from the test input. The only stored value is problem 112's R
  (see below). No other problem ships ref files, so the environment passes them an empty file, which they ignore.

---

## 6 — World map

- Required layout: `K`, then **K row lengths, each equal to K**, then the K×K grid (owner answer 10). An output that is
  just `K` followed by the grid is rejected, because the first grid values would have to equal K. Printing the scenario
  count is also rejected. The blank third line is not needed.
- 1 <= K <= 240. Colours are integers in [1, N].
- Validity: every colour appears; every listed pair of countries touches somewhere; every pair of side-adjacent cells
  with different colours is a listed pair.
- Score: x = K, a = 1.5N, L = 60·max(0, (6 − K/N)/4.5).
- Every test file has T = 1. An input with T != 1 is a grader failure.

## 11 — Palindrome path

- Output parsing (owner answer 13): the move string is the **first line exactly as printed**. One trailing `\r` is
  removed (CRLF). After the first line only whitespace may follow; any other content is invalid. I chose "invalid"
  because the owner allowed only blank lines there. Trailing spaces stay in the sequence (they usually break the
  palindrome). Characters other than `L R U D` (lowercase letters included) are no-op steps that still count toward
  the length.
- Maximum length is 10^6; a longer first line is invalid as soon as the limit is passed.
- Moves into a wall or off the grid leave George in place. The start cell counts as visited. The walk must visit every
  blank cell and end at the exit. The sequence must be a palindrome.
- **`-1` certificate:** the line `-1` (after removing CR) earns 100 if the instance has no solution and 0 otherwise.
  **No solution ⇔ the blank cells are not all connected.** Disconnected ⇒ impossible is trivial. For the other
  direction I wrote a constructive solver (`tools/sol11.cpp`). It runs a two-token search: one token walks forward from
  the start, the other walks backward from the exit along move predecessors, and the two must meet. It built valid
  palindromes for every connected test (tests 1–6 and 8, lengths 1377–1931). Tests 7, 9 and 10 are disconnected, so
  `-1` is the correct answer there and earns 100. The checker therefore decides solvability by connectivity.
- Empty output (or an empty first line) is a length-0 walk. It is valid only when there is one blank cell and
  start = exit, and then it scores 100 (x = 0).
- Score: x = |S|, B = 12·b·max(n, m), L = 60·max(0, 2 − x/B), a = B.

## 15 — Prefix/suffix swap

- Output: m (0 <= m <= 4n), then m pairs x y with x > 0, y > 0, x + y < n. Each operation turns [A|B|C] into [C|B|A].
- The final permutation must equal the lexicographically smallest permutation reachable within 4n operations. For
  n >= 9 the checker uses the identity. Every test has n = 1000, and my test solver (`tools/sol15.py`) sorts each test
  file in 1987–2003 operations, well within 4n. That is consistent with the statement's 2n+1 reference. For n <= 8 the
  checker finds the target by exact BFS, which covers n = 3, where only p and the first/last swap are reachable.
- Score: x = m, a = 2n + 1, L = 60·max(0, (4n − m)/(2n − 1)). m = 0 (input already sorted) scores 100.

## 22 — Tree decomposition (A+B problem)

- Output: K (1 <= K <= 4N), K bags as `s x1 … xs`, then K − 1 edges.
- Bags (owner answer 14): a size of 0 is allowed. Repeated elements are deduplicated; the size field counts listed
  elements, not distinct ones. A bag with more than 4 **distinct** elements is invalid. Elements must be in [1, N].
- The K − 1 edges must form a tree: endpoints in [1, K], no self-loops, no cycles (checked with union–find).
- Graph edges: the N − 1 tree roads plus the ring roads between consecutive leaves (vertices of degree 1) in increasing
  order, cyclically. Every graph edge must lie inside some bag.
- For every vertex j, the bags containing j must be non-empty and connected. Because the decomposition is a tree, this
  holds exactly when (#tree edges whose two bags both contain j) = (#bags containing j) − 1.
- Score: x = K, a = 3N, L = 60·max(0, (5N − K)/(2N)).

## 23 — A=B substring program

- **Program syntax** (owner answer 5): lines are split on `\n`. One trailing `\r` per line is removed. A single
  terminating newline after the last instruction is tolerated. **Every other line, including empty lines, must be a
  valid instruction**: exactly one `=`; the left side has 0–3 characters from `[a-zA-Z0-9]`; the right side is an
  optional exact `(return)` followed by 0–3 characters from `[a-zA-Z0-9]`. Spaces, other parentheses, `(Return)`, and
  more than 1000 instructions are all invalid. An empty file is a program with no instructions; it is syntactically
  valid but wrong on every string.
- **Semantics:** take the first instruction (top to bottom) whose left side occurs. An empty left side always occurs, at
  position 0. A normal instruction replaces the leftmost occurrence. A `(return)` instruction ends the program with its
  right side as the output. With no applicable instruction, the current string is the output. Every executed instruction
  counts toward E, `(return)` included. A string fails if E > 2·max(2L², 50), if the working string ever becomes longer
  than 2·(2L + 10), or if the output is not exactly `1`/`0`.
- **File score** (owner answer 2): 0 if any generated string fails. Otherwise the mean over strings of the per-string
  score (x = E, C = max(2L², 50), a = C, L = 60·max(0, (2C − E)/C)).
- **Test-string generation** (`gen23.h`, owner answer 1). Tid % 100 selects the family and Tid / 100 seeds my own
  deterministic splitmix64 generator. The original generator was not available, so the random families reproduce the
  described **distribution**, not the exact original strings:
  - 1: four hand-picked pairs, my own choice: (`abcabcabcab`,`cabcab`)→1, (`cba`,`cba`)→1, (`ab`,`abc`)→0,
    (`abababababab`,`abba`)→0.
  - 2: 100 pairs; s is 10 random letters; t = s[l..r] with l <= r random; with probability 0.6 one position of t is
    changed to a *different* letter. This gives about 56% answer 1 on average and 60% on this file. I picked the seed
    mixing constant so all three random-family files fall in the owner's 50–60% range.
  - 3 / 4: 100 suffix / prefix pairs of a fresh random 10-letter word: s = w[i:], t = w[j:] (or prefixes of length
    1–10). Answer 1 in 51% / 57% of pairs, and t is often equal to or longer than s.
  - 5: c^99·a vs c^9·b (L = 111, answer 0) and **c^89·a vs c^9·a (L = 101, answer 1)**. The owner gave the lengths
    111 and 101 and "1 of 2" positives but not the exact second pair; this is my reconstruction.
  - 6: c^599·a vs c^99·b (L = 701, answer 0), and a random 500-letter s with t = s[125:375] (L = 751, answer 1).
  - 7–16: block (family − 7) of the 1092² ordered pairs of a/b/c strings of length 1–6. Both s and t are ordered by
    length, then lexicographically; **s is the outer loop**; block b is the pairs [b·T/10, (b+1)·T/10). I chose this
    order because it is the only natural one that reproduces the owner's per-block answer-1 rates of 0.6–1.5% (it gives
    0.62% … 1.54%). Blocks hold 119 246–119 247 strings.
- **Interpreter:** it keeps incremental counts of all substrings of length 1–3, over the alphabet compressed to the
  characters that appear in left-hand sides, plus a bitset of applicable instructions. A step takes about 90 ns on short
  strings and about 0.25 µs on the 751-character strings. On 400 random programs × 20 strings it agreed exactly with a
  naive interpreter (`tools/fuzz23.py`).
- **Timing:** a correct reference program (shift-and sweep, 157 rules, `tools/ab_prog.py`) takes at most 0.16 s per
  file. A correct but deliberately slow program at about the 60-point level (E ≈ C, 37 M executions per block) takes
  about 3.4 s. The theoretical worst case, a correct program using nearly 2C executions on every string (worth about 0
  points), is about 80 M executions, roughly 7 s. That is still inside 10 s here, but a slower grading machine could
  time out; the loss would be essentially nothing.

## 112 — Sphere spread

- Output: min_dist X, then n points (3 reals each); nothing after them.
- Validity: every point must satisfy |p| <= 1 + 1e-9 (absolute = relative tolerance at radius 1). X must match the
  recomputed exact minimum pairwise distance D within 1e-6, absolute or relative. **The score uses the claimed X**
  (owner answer 16). Duplicate points give D = 0, which is valid if X ≈ 0 and scores 0.
- Score: L = 60·X/R; if L <= 60 the score is max(0, L), else min(100, 60 + ln(X/R)).
- **Reference R** (owner answers 3 and 15) is the first token of `checkers/112/ref/<case>.ref`, a stored reference output
  (min_dist line plus n points). A missing, empty, unparsable or non-positive R is a grader failure. **Imperfection:**
  the owner's stored references were not provided, only two anchors: about 0.1052 at n = 1000 and 0.3109 at n = 123,
  described as "a moderately relaxed placement". My experiments show that a Fibonacci spiral on the sphere surface,
  relaxed by repulsion on the surface, matches both anchors (the plain spiral gives 0.0978 / 0.2787). So I generated
  each reference (`tools/ref112.cpp`) as a relaxed surface spiral. I stopped as soon as it reached the power-law curve
  through the anchors, R(n) = 0.1052·(n/1000)^−0.5172, then shrank it radially to land exactly on the curve. The stored
  R ranges from 0.10520 (n = 1000) to 0.31090 (n = 123). The anchor tests (1 and 12) reproduce the owner's numbers
  exactly; other n are interpolated. An R error of 1% changes upper-band scores by only about 0.01 points, and
  lower-band scores by at most 0.6 points. A plain volume-repulsion solver scores 60.2–60.5, which matches "ordinary
  repulsion beats it, well-optimised answers land only slightly above 60".

## 145 — Number Loop construction

- Row parsing (owner answer 6): the first 12 lines are the rows. For each row, characters other than space and `0`–`3`
  are removed from **both ends** (this covers `\r`, tabs and other stray characters at the ends). The result must be
  exactly 12 characters, so rows whose trailing spaces were stripped, or an empty blank row, are invalid. Template blank
  positions must be spaces. `?` positions must hold 0–3 for input 0 and 1–3 for input 1. Lines after the 12th row must
  be whitespace-only. I also accept whitespace-only lines there, a small extension of "empty lines".
- Solution counting: an exact frontier (plug) DP over the 13×13 vertex grid. It uses the bracket encoding for path ends,
  one bit per column for the open top edge of clue cells, a "loop closed" flag (so exactly one non-empty loop is
  counted), counts saturating at 6, and clue pruning as soon as 2, 3 or 4 of a cell's edges are known. On more than 10 000 random
  puzzles up to 4×5 it agreed exactly with brute-force cycle enumeration (`tools/brute145.cpp`).
- Score buckets exactly as stated, with u = (#ones)/56. For c = 1: E = 56 − #ones; E = 0 gives 100; L = 50 + 50u <= 60
  keeps L; otherwise min(100, 60 + ln(44.8/E)).
- **Timing:** typical puzzles take well under 1 s. The worst case I found is all-2 clues: about 0.87 M frontier states,
  2.9 s on this heavily loaded machine (load average about 40), under 60 MB.

## 210 — Fighter scheduling (simulation)

- Input is parsed as tokens (the files use CRLF, and a fighter's `x y` and `G C` sit on separate lines). Coordinates are
  (row, column). Directions: 0 up (row − 1), 1 down, 2 left, 3 right. Cells listed as red bases, plus any `#` cell,
  block movement until destroyed; a `#` cell with no base entry would block forever, which never happens in the tests.
- Output is processed line by line. A line whose only token is `OK` ends a frame; blank lines are ignored. Commands are
  `move id dir`, `attack id dir count`, `fuel id count` and `missile id count`, each with exactly that many strict
  integer arguments, case-sensitive. Anything else is malformed and ignored. Lines longer than 200 bytes are ignored as
  malformed. Commands take effect immediately, in output order (owner answer 7).
- move: needs fuel >= 1, stays inside the grid, and cannot enter an undestroyed red base. Each fighter makes at most one
  *successful* move per frame; later moves in that frame are ignored, and a failed move does not use up the frame's
  move.
- fuel / missile: the fighter must be on a blue base at that moment (there is no "landed" condition). The count must be
  >= 1, <= the base's remaining supply, and <= the fighter's free capacity; otherwise the whole command is ignored,
  with no clamping (owner answer 8). Bases are shared by fighters and deplete.
- attack: the adjacent target must be an undestroyed red base, and 1 <= count <= carried missiles; otherwise ignored.
  A successful attack consumes exactly `count` missiles. The base is destroyed when its cumulative missiles reach d,
  adding v to V once; overkill missiles are simply consumed.
- **d = 0 red bases** (owner answer 4) are destroyed from the start. They are passable, attacks on them are ignored, and
  they never add to V, but their value counts in W.
- Frames (owner answer 11): at most 15 000 `OK`s. Any non-whitespace after the 15 000th `OK` makes the output invalid
  (0 points). Commands after the last `OK` (an unclosed final frame within the limit) are executed.
- Score: W = sum of all red v (from the input); P_low = 100·V/W; if P_low > 60 the score is min(100, 60 + ln(V/(0.6W))),
  so the maximum is about 60.51. W = 0 would give 0.
- Verified against an independent Python simulator (`tools/sim210.py`) on 300 random, malformed command streams and
  120 mutated bot outputs, with no mismatches. Throughput is about 250 MB in 2.7 s.

## 213 — Sequence shift

- Output: x (1 <= x <= n, required even when m = 0), m (0 <= m <= 230n), then m triples l r d with 1 <= l <= r <= n,
  r − l + 1 = x, and d in {0, 1}. d = 0 is a left shift (the first element goes to the end) and d = 1 a right shift,
  consistent with the sample. The final sequence must be 1..n.
- Score: T = m, a = 23n, P_low = 60·max(0, (230n − T)/(207n)). T = 0 scores 100 only for an already-sorted input.
- Worst case (230 000 shifts of length 1000) takes 0.12 s.

## 225 — Set merging

- Output: cnt_E (n <= cnt_E <= 2.2·10^6), then cnt_E − n merges `u v` with 1 <= u, v <= the current cnt and
  max(S_u) < min(S_v), then q set ids in [1, cnt_E].
- Sets are tracked as (size, min, max, two independent random 64-bit sum-hashes of the elements). A merge requires
  g(S_u) < f(S_v), so the merged sets are disjoint and the union's hash is exactly the sum. A required set matches when
  size, min, max and both hashes equal those of {a_l..a_r}; the hash seeds are fixed, so results are deterministic.
- Score: P_low = 100·(1 − cnt_E/2.2e6); if P_low > 60 the score is min(100, 60 + ln(880000/cnt_E)).

---

## Testing summary and known imperfections

- `tools/` holds the test solvers and fuzzers used for each problem, and `tools/regress.sh` runs every checker on every
  test with empty and random-garbage output. Every run printed a valid POINTS line, and no empty output earned points.
  Each checker was also run on valid solver outputs for all its tests, and on hand-made invalid, truncated, extra-output
  and edge-case files.
- Imperfect by necessity:
  1. **Problem 112:** R is my reconstruction (exact at the two owner anchors, interpolated elsewhere).
  2. **Problem 23:** the random families, the four hand-picked pairs and the second family-5 pair are my reconstruction
     of the owner's description, not the original strings. The exhaustive families 7–16 should match the original up
     to the inferred enumeration order.
  3. Pathological cases near the CPU limit: a problem-23 program that is correct but runs near 2C on every string
     (about 7 s, worth about 0 points), and an all-2 problem-145 puzzle (about 3 s).
