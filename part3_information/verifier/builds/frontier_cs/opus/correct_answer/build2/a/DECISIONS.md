# Checker decisions

All checkers are C++17 (`checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
They are called as `check <input> <contestant output> <reference file>`, and the last line they print is
`POINTS <x>` with x in [0, 100]. The line before it gives a short reason (`OK ...` or `WRONG: ...`).

## Conventions shared by all checkers

* **Parsing.** Everything is token-based and whitespace-insensitive: spaces, tabs, CR/LF and trailing
  newlines are all fine. Problems 145 (fixed 12x12 character layout), 23 (a program, read line by line) and
  210 (line-oriented commands) are the exceptions; see below.
* **Integers.** These must be plain decimal integers (optional sign) within the stated range. `5.0` and
  `1e3` are rejected for integer fields.
* **Reals.** These are accepted in decimal or scientific notation. NaN and infinity are rejected.
* **Extra output.** Any non-whitespace output after a complete answer makes the answer invalid (0 points).
  The statements define the output exactly, and silently ignoring junk could hide a misaligned answer.
  210 is the exception: its statement says malformed lines are ignored.
* **Robustness.** The output is streamed, never loaded whole. Over-long tokens are rejected as soon as
  they exceed the longest legal length, and reading stops there. Allocations are bounded by the
  statement's limits, and every count is range-checked before anything is allocated. I fuzzed all 10
  checkers on every test input with empty files, 1 MB of random bytes, numeric junk, a 300 MB single token,
  300 MB of newlines, 150 million junk lines and 33 million command lines. None crashed, and every run
  printed a well-formed `POINTS` line. The slowest run took about 1.1 s (210 on the command-line flood),
  and memory stayed small.
* **Scoring.** Each checker implements the statement's formulas literally:
  `P = 100 if x = 0; P = L(x) if L(x) <= 60; else min(100, 60 + ln(a/x))` (or `ln(x/a)` when maximising).
  Results are clamped to [0, 100]. Invalid or infeasible output always gets 0.
* **Reference files.** Only problem 112 needs one (`checkers/112/ref/<case>.ref`). Every other score
  can be computed from the input alone, and those checkers ignore the third argument.

## 6 — World Map

* **Format.** The output follows the sample grader: `P`, then the `P` row lengths, then the rows. The
  "intentionally blank" line is just whitespace. One block per scenario in the input; all tests have
  T = 1.
* **Checks.**
  * 1 <= K <= 240.
  * Every row length must equal K, so the map is square.
  * Cells must be in [1, N].
  * Every colour appears.
  * Every listed pair is realised by some side-adjacent cell pair.
  * Every side-adjacent pair of differently coloured cells is a listed pair.
* **Score.** x = K, a = 1.5N, L = 60·max(0, (6 − K/N)/4.5).
* **Multiple scenarios.** If an input ever had T > 1, the file score would be the mean over scenarios.
  This never happens in the test set.

## 11 — Palindrome Path

* **Format.** The whole output must be a single token: either `-1` or a string over `LRUD` of length at
  most 10^6. An empty output (or a blank line) means the empty move sequence. Trailing spaces and newlines
  are tolerated. Internal whitespace, lowercase letters or extra tokens make the answer invalid.
* **Validation.** Simulate the moves (a blocked move means staying put). The start counts as visited.
  The string must be a palindrome, every blank cell must be visited, and the walk must end at the exit.
* **When `-1` is correct.** The checker accepts `-1` exactly when some blank cell is unreachable from the
  start (BFS). In that case no walk can visit every cell, so `-1` earns the 100-point "impossibility
  certificate". If every cell is reachable, `-1` scores 0.
  * This rule needs "connected ⇒ solvable". I checked it offline for every connected test input by
    building a palindrome with a synchronizing-word construction, `rev(D)·rev(Z)·Z·D`. Here Z sends every
    cell of the maze to a single cell z (built greedily by merging pairs via BFS on the pair automaton), and
    D is a DFS tour from z that ends at the exit.
  * Result: tests 1–6 and 8 are solvable (my walks are 3512–3852 moves long, about 64.4 points). Tests 7,
    9 and 10 contain unreachable blank cells, so they are impossible.
* **Score.** x = |S|, B = 12·b·max(n, m) where b is the number of blank cells, a = B,
  L = 60·max(0, 2 − x/B). x = 0 earns 100. Being valid already requires that no moves were needed.

## 15 — Prefix/suffix swap

* **Target permutation.** The statement asks for the lexicographically smallest permutation reachable
  within 4n operations.
  * A BFS over S_n for n = 4..9 shows every permutation is reachable when n >= 4. The diameter is at most 7.
  * All tests have n = 1000. My constructive solver sorts every test in 1000–1009 operations (≤ 4n),
    growing a sorted block alternately from both ends at one operation per element.
  * So the target is the identity whenever n >= 4. For n = 3 the only legal operation is (1, 1), so the
    target is min(p, p with p1 and p3 swapped). This is implemented for completeness only.
* **Checks.** 0 <= m <= 4n; each operation has x >= 1, y >= 1, x + y < n; the final permutation must equal
  the target. Any other final permutation scores 0, even if it is sorted except for its tail.
  * The provided reference solution ends unsorted on 6 of the 10 tests (for example `…, 1000, 999`) and
    correctly gets 0 on those.
* **Score.** x = m, a = 2n + 1, L = 60·max(0, (4n − m)/(2n − 1)). m = 0 earns 100, which is possible only
  for an already sorted input.

## 22 — Tree decomposition (A+B Problem)

* **Checks.**
  * 1 <= K <= 4N.
  * Each bag declares a size in [0, 4] (empty bags allowed), followed by that many elements in [1, N].
    Duplicates inside a bag are rejected because the declared size must be the set's size.
  * Exactly K − 1 edges, endpoints in [1, K], and they must form a tree. A DSU rejects self-loops and
    cycles.
  * Every vertex j appears in some bag, and its bags induce a connected subtree. This is checked as: the
    number of tree edges whose two bags both contain j equals (number of bags containing j) − 1.
  * Every road is covered by some bag: all tree roads (p_i, i+1) and all ring roads between consecutive
    leaves (degree-1 vertices, sorted increasingly, cyclically).
* **Testing.** Cross-checked against an independent Python validator on 308 random valid and mutated
  instances.
* **Score.** x = K, a = 3N, L = 60·max(0, (5N − K)/(2N)).

## 23 — A=B

* **Program format.**
  * Lines are trimmed of surrounding whitespace, CR included; empty lines are skipped.
  * Every other line must contain exactly one `=`. If the right side starts with `(return)`, the
    instruction is a return.
  * string1 and string2 may use only `[a-zA-Z0-9]`, have at most 3 characters, and may be empty.
  * At most 1000 instructions.
  * Any violation makes the program invalid (0 points).
* **Semantics.**
  * Each step runs the first instruction (top to bottom) whose string1 occurs in the current string; an
    empty string1 always occurs, at position 0. The step replaces the leftmost occurrence, or, for a
    return instruction, ends with string2 as the output.
  * If no instruction applies, the output is the current string.
  * Every executed instruction counts toward E, including the return.
  * Limits: E <= 2·max(2L², 50), and the string length after every step is at most 2·(2L + 10).
  * The output must be exactly `1` (t is a substring of s) or `0`.
* **Test strings.** The statement leaves these to the checker. They are generated deterministically from
  Tid with a SplitMix64 stream (`checkers/23/gen.h`):
  * 10 strings `sSt` per file, with s and t over {a, b, c}.
  * Lengths: about 1000, 980, 700, 500, 300, 150, 60, 20, 8 and 3, with small jitter; always 3 <= L <= 1000.
  * Case types are shuffled: t is a substring, a near miss (a substring with one character mutated),
    random, |t| > |s|, or t = s / a prefix of s.
  * Alphabet size is 1, 2 or 3.
  * The true answer is always recomputed with a plain substring search. The 16 test files contain 81 "1"
    answers and 79 "0" answers.
* **Strictness.** The statement says a program is correct only if it is correct on every string. So a
  wrong answer or a broken limit on any string gives the whole file 0. Otherwise each string scores
  x = E, a = C = max(2l², 50), L = 60·max(0, (2C − E)/C), and the file score is the mean over its 10 strings.
* **Speed.** The interpreter tracks per-block occurrence counts for every string1 the program uses (block
  size 128), with a bitset that selects the active instruction.
  * It agrees exactly (output, step count, failure kind) with a naive interpreter on 30 000 random
    program/string pairs, tested with block sizes 4 and 128.
  * Programs that run all the way to the execution limit on an L ≈ 1000 string take 0.3–0.9 s, so even a
    correct but near-limit program finishes the 10 strings in a few seconds.
  * The provided reference program is correct on all 160 strings (about 62 points per file), which also
    confirms the semantics.

## 112 — SphereSpread

* **Checks.**
  * Exactly 1 + 3n reals.
  * Every point satisfies |p| <= 1 + 1e-9, computed in long double.
  * The claimed min_dist X must match the actual minimum pairwise distance D within an absolute or
    relative error of 1e-6.
  * The score uses the claimed X, as the statement says.
* **Reference distance R.** The statement says R is "stored" but not where it comes from.
  * The provided reference solver is not usable as R: its repulsion step diverges and gives D ≈ 0.001–0.005
    for n ≈ 1000, far below even a plain Fibonacci sphere (about 0.1).
  * Points may lie inside the ball, and good packings fill the volume.
  * So R is the best value from my own offline optimiser (`work/opt112.cpp`): FCC-lattice and Fibonacci
    starts, then FIRE-based overlap minimisation inside the ball, 90 s per n.
  * I also enforce monotonicity: R(n) = max over tested m >= n of best(m). Deleting points from an
    m-point configuration is valid for n, so every R is actually achievable.
  * Values: about 0.1844–0.1850 for n = 990…1000 and 0.3969 for n = 123. They are stored in
    `checkers/112/ref/<case>.ref`.
  * In effect, 60 points means matching a strong optimiser. Weaker placements score proportionally lower
    (60·X/R), and only beating it earns more (60 + ln(X/R)).
* **Missing reference.** If a reference file is missing or empty, the checker reports 0 points with an
  internal-error message.

## 145 — Number Loop construction

* **Format.** Exactly 12 lines of exactly 12 characters. Trailing spaces are significant, as the statement
  says. CRLF line endings, a missing final newline, and blank lines after the 12th line are tolerated.
  Blank template positions must be spaces. `?` positions must be digits in {0..3} (input 0) or {1..3}
  (input 1).
* **Counting.** Solutions are counted exactly (saturated at 6) by a frontier ("plug") DP over the 13×13
  lattice points.
  * Path connectivity uses a bracket encoding.
  * One bit per clue face remembers that face's top edge, and clues are pruned early from partially decided
    faces.
  * "One non-empty closed loop": closing a loop is allowed only when no other open path remains, and no
    edges may follow it.
* **Testing.** The DP matches brute-force enumeration on 200 random small puzzles (up to 3×3 and 1×5). With
  no clues it reproduces the known cycle counts of k×k grids for k = 1..6 (1, 13, 213, 9349, 1222363,
  487150371). On the real template it never took more than 0.45 s in my stress runs.
* **Score.** c = min(#solutions, 6), u = #('1' clues)/56, with the statement's bucket table. When c = 1:
  E = #(clues that are not 1); E = 0 earns 100; otherwise L = 50 + 50u if L <= 60, else
  min(100, 60 + ln(44.8/E)). c = 0 earns 0.

## 210 — Fighter scheduling (blue side)

The statement leaves many simulation details open. My choices make every plan that never over-requests
behave identically under the stricter readings.

* **Input.** Bases are given as `x y` then `g c d v`. For blue bases only g and c matter; for red bases only
  d and v. W is the sum of all red base values.
* **Reading.**
  * The output is read line by line.
  * A line consisting of the single token `OK` ends a frame.
  * Empty lines are ignored.
  * Every other line is a command. Malformed, unknown or infeasible commands are silently ignored (they do
    not zero the score, as the statement says), and so are lines longer than 512 characters or with more
    than 4 tokens.
  * Command names are case-sensitive, and arguments must be plain integers. Integer arguments that are
    absurdly large saturate rather than being rejected.
  * At most 10 million non-blank lines are processed. A sensible plan needs far fewer (10 fighters × a few
    commands × 15000 frames is under 1 million), so the cap only stops adversarial outputs from exhausting
    the time limit.
* **Frames.**
  * Only the first 15000 frames count. Everything after the 15000th `OK` is ignored.
  * If the output ends without a final `OK`, the commands already read still count: commands execute
    immediately, in order, within the frame.
* **`move id dir`** (0 up, 1 down, 2 left, 3 right).
  * Each fighter gets at most one *successful* move per frame; failed attempts don't use it up.
  * The move needs at least 1 fuel and a target cell inside the grid that is not an undestroyed red base.
  * It costs 1 fuel.
  * Fighters may share cells, and destroyed red bases may be entered.
* **`fuel id count` / `missile id count`.**
  * The fighter must currently stand on a blue base, and count must be >= 0.
  * The amount transferred is min(count, base's remaining supply, capacity − current load). Over-requests
    are capped, not rejected ("up to remaining base supply and tank capacity").
  * Allowed any number of times per frame, including in the same frame as a move.
* **`attack id dir count`.**
  * The adjacent target cell must hold an undestroyed red base.
  * count must satisfy 0 <= count <= the fighter's missiles; exactly count missiles are used.
  * The base is destroyed once its cumulative received missiles reach its defense d, and its value v is
    added to V once.
  * A base with d = 0 is therefore destroyed by any attack, even one with count 0, but it is *not*
    destroyed before being attacked. This matters for tests 2 and 3, which contain 114 and 241 such bases.
    It matches the provided reference solution's own model (it sends `attack … 0` for such bases).
  * Several attacks per frame are allowed.
* **Score.** P_low = 100·V/W; if P_low > 60, P = min(100, 60 + ln(V/(0.6W))). The maximum is therefore
  60 + ln(5/3) ≈ 60.51.
* **Testing.**
  * The simulator agrees with an independent Python simulator on 150 random command streams that include
    invalid commands.
  * Every command the provided reference solution issued was executed (none ignored), so its model and
    mine agree.

## 213 — Sequence Shift

* **Checks.**
  * The first token x must be in [1, n], even when m = 0.
  * 0 <= m <= 230n.
  * Each operation has 1 <= l <= r <= n, r − l + 1 = x, and d ∈ {0, 1}, where 0 is a left cyclic shift
    and 1 a right one, as in the example.
  * The final sequence must be 1..n.
* **Score.** T = m, a = 23n, P_low = 60·max(0, (230n − T)/(207n)). T = 0 on an already sorted input earns
  100.

## 225 — Set merging

* **Checks.**
  * n <= cnt_E <= 2.2·10^6, followed by exactly cnt_E − n merges, then q answers.
  * For merge number c, 1 <= u, v <= c − 1 and g(S_u) < f(S_v).
  * Each S_{k_i} must equal {a_u : l_i <= u <= r_i}.
* **How sets are compared.** Because merges are always disjoint, each set is stored as
  (min, max, size, two independent random 64-bit additive hashes). Comparing all five against the target
  range's values (sparse table for min/max, prefix sums for the hashes) has a false-accept probability of
  about 2^-128.
* **Testing.** Agrees with an explicit-set Python model on 300 random valid and mutated cases. A
  1.34M-merge output is checked in about 0.15 s.
* **Score.** x = cnt_E, a = 880000, P_low = 100·(1 − cnt_E/2.2·10^6).

## Known limitations

* **11.** "Reachable ⇒ solvable" was verified only for the given test inputs, by explicit construction,
  not proven in general. If new inputs are added, re-run `work/sol11b.cpp`. If it ever fails on a connected
  maze, the `-1` rule would need revisiting.
* **112.** The score depends on my chosen reference R. A stronger optimiser could beat it slightly
  (the upper band is 60 + ln(X/R)).
* **15.** The identity target assumes n >= 4, which every test satisfies. n = 3 is handled; the statement
  guarantees n >= 3.

Helper programs used to produce or validate these decisions are kept in `work/` (including `work/common_chk/chk.h`, the master copy of the shared header): solvers, optimisers,
generators, brute-force and differential test harnesses.
