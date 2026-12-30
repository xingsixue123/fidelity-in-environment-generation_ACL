# Checker decisions

All checkers print `POINTS <x>` (x in [0,100], 6 decimals) as the last stdout line, and print
`POINTS 0` for any malformed, infeasible, oversized or unreadable output (including a missing file).
C++ checkers (145, 210, 213, 22, 225, 23) parse with a bounded streaming reader (`tokreader.h`):
integers must be plain decimal tokens (optional sign, at most 18 digits, nothing glued on).
Python checkers (11, 112, 15, 6) wrap everything in a catch-all handler that prints `POINTS 0`.

**Agreement with the graded examples.** For problems 11, 112, 145, 15, 210, 213, 22, 225 and 6, every
graded case agrees with the owner's points to within 1e-6 (432 cases). For problem 23, pass/fail agrees
on all 48 cases, and the nonzero scores differ by at most 0.3 points (see the problem 23 section).

**General rule on extra output.** In problem 11 the owner gave 0 to otherwise-valid walks that were
followed by a stray line `x`. I therefore treat trailing tokens after the expected output as invalid in
every problem whose output has a fixed structure (11, 112, 15, 6, 213, 22, 225). Exceptions: in 145,
trailing blank lines are allowed; in 210, unparseable lines are ignored, as that statement requires.

The score formulas are implemented exactly as written in each statement. That covers the lower-band
continuation, the switch to `60+ln(r)` only when the lower band exceeds 60, the cap at 100, and the
`x=0 -> 100` rules.

---

## 11 – Palindrome Path
* **Output parsing:** the output is split into whitespace tokens. Zero tokens means the empty walk. More
  than one token gives 0, which matches the owner zeroing walks followed by a stray `x` line.
* **Walk validity:** characters must be `LRUD`, length at most 10^6, the walk must be a palindrome, it
  must visit every blank cell (the start counts as visited) and it must end at the exit.
* **`-1` (impossibility claim):** scores 100 exactly when some blank cell is unreachable from the start,
  and 0 otherwise. The checker relies on the fact that a palindromic covering walk exists iff all blank
  cells are connected to the start. I verified this by exhaustive search over every grid up to 3×3 and
  1×4/2×4, for all start and exit cells: the search tracks the forward walker from the start and the
  backward walker from the exit, with blocked-move ambiguity. It also matches the owner: `-1` earned
  100 on tests 7, 9 and 10, which are exactly the tests with unreachable blanks.
* **Score:** B = 12·b·max(n,m), using the statement's formula. The empty walk (only when b=1 and the
  start equals the exit) scores 100.

## 112 – SphereSpread
* **Reference R:** `ref/<case>.ref` holds the reference minimum distance for each test. These values are
  ex2's claimed `min_dist` values. ex2's own placements are invalid (they contain duplicate points), but
  its claims reproduce every owner score of ex1 to 1e-6 via P = 60·X/R. The same values are embedded
  in the checker keyed by n, so an empty reference file still works. Unknown n values fall back to
  log-log interpolation of the table.
* **Output format:** exactly 1 + 3n finite real tokens; anything else scores 0. Output larger than 2 MB
  scores 0 (a valid output is under 100 KB).
* **Sphere constraint:** each point needs |p| ≤ 1 + 1e-9.
* **Claimed distance:** it must satisfy |X − actual| ≤ 1e-6·max(1, actual), where `actual` is the
  exact minimum over all pairs.
* **Score:** uses the claimed X, as the statement says. P = 60X/R if that is at most 60, otherwise
  min(100, 60 + ln(X/R)). X ≤ 0 scores 0.

## 145 – Number Loop Construction
* **Format:** the template is hard-coded, copied byte for byte from the statement. Input `0` allows
  digits 0–3 and input `1` allows digits 1–3. Template blanks must be spaces.
* **Lenient parsing:** CR before LF is accepted. Lines shorter than 12 characters are padded with
  spaces, so trimmed trailing spaces are fine. Whitespace past column 12 and blank lines after line 12
  are accepted. Fewer than 12 lines, or any other character, scores 0.
* **Solution count c (capped at 6):** computed exactly by a frontier ("plug") DP over the 13×13 grid
  points. It keeps bracket-encoded connectivity plus one remembered top-edge bit per clue column, and
  checks each clue exactly when its last edge is decided. Only one non-empty loop is allowed (a loop
  may close only when no other path is open). Counts saturate at 6.
* **DP validation:** the DP matches brute-force enumeration of every edge subset on 430 random small
  puzzles. On the real template the worst case found (by a hill-climbing search for the maximum state
  count) is about 870k states, under 1 s and 80 MB.
* **Score:** uses the statement's buckets. In the c=1 bucket: 100 if all 56 clues are 1; otherwise L
  if L ≤ 60; otherwise min(100, 60 + ln(44.8/E)).

## 15 – Prefix/suffix swap permutation
* **Target permutation:** for n ≥ 4 the target is the identity. BFS for n = 4..8 shows every
  permutation is reachable within at most 6 operations, far below 4n. For n = 3 the only operation is
  (1,1), so the target is min(p, reverse(p)).
* **Output:** m, then m pairs, with exactly 1 + 2m integer tokens. Requires 0 ≤ m ≤ 4n and, for each
  pair, x > 0, y > 0, x + y < n. The final permutation must equal the target.
* **Score:** m = 0 scores 100 (only when p is already the target). Otherwise the statement's L/ln
  formula with a = 2n + 1. Output larger than 2 MB scores 0.

## 210 – Fighter scheduling simulation
The rules below reproduce all 30 graded cases exactly. The d=0 rule is pinned down by the data: tests 2
and 3 contain d=0 bases. The other choices could not be distinguished by the graded data.
* **Processing:** commands run sequentially in output order. A line consisting only of `OK` ends a
  frame. At most 15000 frames are simulated; anything after the 15000th `OK` is ignored. Commands after
  the last `OK` (before the cap) are still executed. Malformed, unknown, wrongly-sized or infeasible
  lines are ignored, as the statement requires.
* **move:** at most one successful move per fighter per frame. It needs fuel ≥ 1, must stay inside the
  grid, and cannot enter an undestroyed red base. It costs 1 fuel.
* **fuel / missile:** the fighter must be on a blue base. The transfer is clamped to
  min(count, base supply, remaining capacity), following the statement's "up to" wording. A negative
  count is ignored.
* **attack:** requires 1 ≤ count ≤ missiles carried and an adjacent, undestroyed red base. The missiles
  are consumed, and the base is destroyed when its cumulative received missiles reach d.
* **d=0 bases:** they are **not** destroyed initially; they need an attack. Counting them as destroyed
  from the start would give ex1 11.99 on test 2 instead of the owner's 1.44.
* **Score:** V is the total value of destroyed bases and W the total value of all red bases. P_low =
  100V/W; when it exceeds 60, the score is min(100, 60 + ln(V/(0.6W))). W = 0 scores 0.

## 213 – Sequence Shift
* **Output:** exactly 2 + 3m integer tokens. Requires 1 ≤ x ≤ n, 0 ≤ m ≤ 230n, and for each operation
  r − l + 1 = x, 1 ≤ l ≤ r ≤ n, d ∈ {0,1}. d=0 is a left rotation (the leftmost element moves to the
  right end).
* **Final state:** the sequence must be 1..n at the end.
* **Score:** T = m; T = 0 scores 100. Otherwise the statement's formula with a = 23n.

## 22 – Tree decomposition (tree + outer ring)
* **Outer ring:** the leaves are the degree-1 vertices of the input tree in increasing order. The ring
  connects consecutive leaves cyclically.
* **Output:** requires 1 ≤ K ≤ 4N. Bag sizes must be 0–4. Elements must lie in 1..N, and a repeated
  element within one bag scores 0. There must be exactly K − 1 edges with valid, distinct endpoints;
  the checker uses union-find to reject cycles, so the edges form a tree. No extra tokens are allowed.
* **Every vertex** appears in at least one bag.
* **Every tree and ring edge** lies inside some bag (checked against a sorted list of all bag pairs).
* **Running intersection:** for each vertex j, the number of tree edges whose two bags both contain j
  must equal (#bags containing j) − 1.
* **Score:** the statement's formula with a = 3N.

## 225 – Set merging
* **Output:** cnt_E must satisfy n ≤ cnt_E ≤ 2.2·10^6. Each merge needs 1 ≤ u, v < (index of the new
  set) and g(S_u) < f(S_v). Each k_i must be in [1, cnt_E]. No extra tokens are allowed.
* **Set equality:** each set is represented by its size plus two independent random 64-bit additive
  hashes of its elements (the sets in a merge are disjoint, so the hashes add). These are compared with
  prefix sums over the query range. The chance of a false match is negligible.
* **Score:** the statement's formula with a = 880000.

## 23 – A=B (**approximate; see caveat**)
* **Program parsing:** each line is trimmed and blank lines are skipped. Every other line must contain
  exactly one `=`. A right-hand side starting with `(return)` is a return instruction. Both sides must
  have length ≤ 3 and use only `[a-zA-Z0-9]`. At most 1000 instructions are allowed, and an empty
  program scores 0.
* **Execution:** the first applicable line (from the top) runs on the leftmost occurrence. An empty
  left side matches at position 0. E counts every executed line, including the final `(return)`.
* **Hard limits:** E ≤ 2·max(2L², 50) and string length ≤ 2·(2L + 10). The output must be exactly `1`
  or `0` and be correct. L is the length of the whole input string `sSt`.
* **Implementation:** the interpreter keeps counts of all substrings of length ≤ 3 and a bitset of
  applicable lines. The leftmost occurrence is found via `memchr` on the pattern's rarest character,
  falling back to `memmem` when every character is common. The worst case measured is about 0.2 s per
  4M executions. It reproduces statement examples 1, 3 and 4. Examples 5 and 6 break the program rules
  (sides longer than 3 characters, a `+` character), so the parser correctly rejects them.
* **Scoring:** each string is scored with the statement's formula (C = max(2L², 50)). The file score is
  their mean. **Any wrong answer or limit violation on any string makes the file score 0.** This matches
  the owner's exact zeros, and the statement says a program is correct only if it is right on every
  string.
* **Caveat – the test strings are my own generator.** The owner generates strings from Tid with an
  unknown generator, which cannot be reproduced. Mine is deterministic in Tid. The mode is Tid mod 100;
  every official Tid ends in its file number 01–16, which suggests the original works the same way.
  Values outside 1–16 map to 1 + Tid mod 16.

  | Mode | Strings | Length range | Allows \|t\| > \|s\| |
  |---|---|---|---|
  | 1 | 40 | L ≤ 18 | no |
  | 2 | 40 | L ≤ 36 | no |
  | 3 | 30 | L ≤ 20 | yes |
  | 4 | 30 | L ≤ 60 | yes |
  | 5, 6 | 8 | L ≤ 1000 | no |
  | 7–10 | 8 | 100 ≤ L ≤ 1000 | yes |
  | 11–16 | 100 | L ≤ 13 | no |

  Each file contains random, planted, near-miss, unary/periodic and planted-at-end cases. It always has
  at least one positive and one negative case, and modes 3, 4 and 7–10 always contain a |t| > |s| case.

  The parameters were calibrated against the graded examples:
  - ex1's program is correct exactly when |t| ≤ |s|. The owner zeroed it on files 3, 4 and 7–10 and
    gave it about 61–62 elsewhere, so only those files contain |t| > |s| strings.
  - ex2's program always answers 0, so every file contains a positive case.
  - ex1's per-file scores under my generator are within 0.3 points of the owner's, and its pass/fail
    pattern is identical.

  Scores for other programs will match the owner's only approximately; the pass/fail outcome is the
  most reliable part.
* **Safety:** a CPU guard stops at 8 s. If it triggers, the file is scored as the mean over the strings
  finished so far, or 0 if none finished.

## 6 – World Map
* **Input:** the input may hold T scenarios (all tests have T = 1). Each scenario's output is P, then
  P row lengths Q[i], then the rows. Parsing is by whitespace tokens, so the "intentionally blank" line
  3 is optional; ex1 omitted it and the owner accepted it. No extra tokens are allowed, and output
  larger than 2 MB scores 0.
* **Map validity:** requires 1 ≤ K ≤ 240 with every Q[i] = K. Colors must be in 1..N and every color
  must appear. Every listed adjacency must occur between side-adjacent cells, and every pair of
  differently colored side-adjacent cells must be a listed adjacency.
* **Score:** the statement's formula with a = 1.5N. With several scenarios the minimum is taken.

## Imperfections
* **23:** the generator is a calibrated stand-in for the owner's unknown one (see above). It is the only
  checker that is not exact by construction.
* **210:** fuel/missile clamping and requiring an attack count ≥ 1 are interpretations the graded data
  could not confirm.
* **Strictness on trailing garbage:** in 112, 15, 6, 213, 22 and 225 this follows the problem 11
  evidence rather than direct evidence for those problems.
