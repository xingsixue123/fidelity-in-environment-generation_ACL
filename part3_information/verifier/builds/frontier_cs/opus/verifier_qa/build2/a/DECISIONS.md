# DECISIONS

Checkers for 10 problems: `checkers/<id>/check.cpp`. Each is C++17 and compiles with
`g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`. Each is called as
`check <input> <contestant output> <reference file>` and prints `POINTS <x>` (x in [0,100], 6 decimals) as its
last stdout line, with optional diagnostic lines before it.

## Conventions shared by all checkers

- **Reference files (owner answer 15).** Only problem 112 reads a reference: R from `checkers/112/ref/<case>.ref`.
  Every other reference value (2n+1, 3N, 1.5N, 23n, 880000, 0.6W, 44.8, 12·b·max(n,m), max(2L²,50)) is computed
  from the test input and fixed constants. Those checkers ignore the reference argument, and an empty file is
  fine.
- **Invalid output → 0.** Malformed, infeasible or incomplete output prints `POINTS 0.000000` with a one-line
  reason. One exception: problem 210 ignores malformed or infeasible command lines, as its statement requires.
- **Token-based problems (6, 15, 22, 112, 213, 225; owner answer 9).**
  - Any whitespace (space, tab, CR, LF, VT, FF, in any amount) separates tokens, and line layout is free.
  - Any non-whitespace after a complete answer makes the output invalid.
  - Integers: an optional sign plus decimal digits, magnitude below 10^18; `5.0`, hex or other text is
    malformed.
  - Reals (problem 112 only): decimal or scientific notation only; nan, inf and hex floats are rejected.
  - The shared reader `tokreader.h` is copied into each of these checker directories.
- **Robustness.** Contestant output is always streamed with fixed-size buffers, never loaded whole.
  - Memory is bounded by the problem's own limits, for example ≤ 2.2M sets in problem 225 and ≤ 4N bags in
    problem 22. Over-long tokens, huge counts and binary junk fail fast.
  - Tested: 300 MB of random bytes is rejected in ≤ 0.01 s by every token checker, and a valid answer followed
    by 500 MB of spaces is still accepted in 0.6 s.
  - Problem-specific caps are listed under each problem: 210 rejects outputs over 1 GiB, 23 over 1 MiB, and 11
    rejects a first line over 10^6 characters.
- **Scores** are clamped to [0,100]; NaN becomes 0. The common minimisation rule is: P = 100 if x = 0; P = L(x)
  if L(x) ≤ 60; otherwise P = min(100, 60 + ln(a/x)).
- **Problem 112 grader failure.** Its only failure mode that is not a contestant score is a missing or
  non-positive R. It then prints `GRADER FAILURE`, exits with status 2 and prints no POINTS line (owner answer
  15).

## Which checkers are imperfect

- **23:** the test strings come from my reimplementation of the owner-described generator, not the original. The
  families, sizes, lengths and answer ratios match the description; the exact strings and the four hand-picked
  pairs do not.
- **112:** the per-test R values come from a power law fitted through the owner's two anchor values (0.1052 at
  n=1000, 0.3109 at n=123). They are not the owner's stored outputs and are probably within ±1–2% of them.
- **11:** "solution exists iff all blank cells are connected" is backed by exhaustive brute force on small grids
  and by a constructive solver on every connected test, not by a formal proof.
- **145:** the solution count is exact (a frontier DP checked against brute force), but its runtime has no
  proven worst-case bound. The slowest fills found (all-2 and hill-climbed variants) take ≈0.7–1.2 s CPU and
  40–75 MB, and 120 random fills took at most 1.23 s. A hypothetical far worse fill could time out; it would be
  a very loose puzzle worth at most ~10 points anyway.
- All other checkers follow the statement and the owner's answers exactly as far as I can tell.

`scratch/` holds the test solvers, brute-force cross-checkers and test cases behind the "Testing" notes below.
It is not needed by the checkers.

# Per-problem decisions

## Problem 6 — World Map (`checkers/6/check.cpp`, no ref files)

- **Output format (owner answers 9, 10).** Tokens separated by any whitespace; line layout is free (the blank
  third line is optional). Required order: `K`, then the row-length line (K integers, each must equal K), then
  K·K colours. A map printed as "K then grid" without the row-length line is rejected. The scenario count must
  not be printed (it would be read as K and fail the row-length check). Any non-whitespace after the last grid
  value → invalid.
- **Validity.** 1 ≤ K ≤ 240; every colour in [1,N]; every country appears; every adjacent pair of cells with
  different colours is a listed pair; every listed pair occurs at least once as adjacent cells.
- **Integers.** Optional sign, decimal digits; `4.0`, hex, or tokens too long are malformed → 0.
- **Score.** x = K, a = 1.5N, L(x) = 60·max(0,(6−x/N)/4.5); L if L ≤ 60 (i.e. K ≥ 1.5N), else
  min(100, 60+ln(1.5N/K)). x=0 cannot occur (K ≥ 1).
- **Multiple scenarios.** All test files have T=1. If T>1 the checker would read T maps in sequence and average
  their scores (not exercised).
- **Testing.** A DFS-Euler-tour construction (K≈4N) is accepted on all 10 tests (28–50 points). A brute-forced
  K=3 map for test 7 scores 60.69. Rejected as expected: no row-length line, a printed scenario count, wrong row
  length, colour out of range, non-adjacent neighbours, missing country, missing adjacency, truncated output,
  extra token, K=0, K=241, a float, and a 100 MB token. CRLF is accepted.

## Problem 11 — Palindrome Path (`checkers/11/check.cpp`, no ref files)

- **Parsing (owner answer 13).** The move string is the first line of the output exactly as printed. Only one
  trailing `\r` is stripped, so CRLF line endings are accepted. Spaces are kept, so trailing or leading spaces
  become part of the sequence and usually break the palindrome. The first line is read as a stream and is never
  stored beyond 10^6+1 characters; a longer line is invalid.
- **Content after the first line.** It may contain only whitespace (blank lines, spaces, tabs, `\r`). Any other
  character after the first line makes the output invalid (0).
- **Empty output.** An empty file, or an empty first line, is an empty move string (length 0). It is valid only
  when there is one blank cell and start = exit, and then it scores 100 (x=0). On the real tests it scores 0.
- **Characters other than `L`, `R`, `U`, `D`** (including lowercase) are no-op steps. They count toward the
  length and the palindrome check, but they do not move. So `lrud` in practice fails the visiting/exit check.
- **Validity of a move string.** Length ≤ 10^6, a palindrome, every blank cell visited (the start counts as
  visited), and the walk ends on the exit.
- **Impossibility claim.** It is recognised only when the first line is exactly `-1` (after the CRLF strip);
  `-1 ` with a trailing space is treated as a move string. It earns 100 if no solution exists and 0 otherwise.
  If no solution exists, any move string earns 0.
- **When a solution exists.** A solution exists exactly when every blank cell is 4-connected to the start, and
  the checker tests this with a BFS over blank cells. Tests 7, 9 and 10 are disconnected, so `-1` is the only
  output that scores on them (100). Tests 1-6 and 8 are connected.
  - Model used to check the rule: write the walk as S = T [c] rev(T). A forward token A runs T from the start. A
    backward token B runs from the exit: a predecessor of B under move c is B−dir(c) if that cell is blank, or B
    itself if move c is blocked at B. A solution exists iff some T brings A and B to the same cell (or one
    middle move apart) with the union of both trajectories covering every blank cell.
  - Verification: a brute-force search over (A, B, visited-mask) states. It covered every blank subset of 1×1 to
    1×12, 2×2 to 2×6, 3×3, 3×4 and 4×3, and random dense samples of 4×4, 3×5, 4×5, 5×5, 3×6 and 6×6. That is
    about 1.9M (start, exit) pairs, with 0 disagreements with "connected ⇔ solvable".
  - This rests on small-grid brute force plus constructive success on the real tests, not on a proof.
- **Score.** x = |S|, B = 12·b·max(n,m), L = 60·max(0, 2−x/B). P = 100 if x = 0; L if L ≤ 60; otherwise
  min(100, 60+ln(B/x)). A valid walk of length ≥ 2B is valid but scores 0.
- **Testing.**
  - A greedy pair-space BFS solver (`scratch/11/solve.cpp`) produces walks of length 1581-2329 on tests 1-6 and 8
    (about 65 points each). The checker accepts them.
  - An independent Python verifier agrees with the checker on all real-test outputs, on 18 crafted edge cases
    (CRLF, trailing blank lines, trailing or leading space, lowercase, non-palindrome, truncated walk, extra
    content, empty output, `-1` variants, more than 10^6 characters, lower-band lengths of 400k and 10^6) and on
    1900 random small cases.
  - A 300 MB first line or 300 MB of trailing whitespace is handled in under 0.4 s with about 5 MB of memory.

## Problem 15 — prefix/suffix swap (`checkers/15/check.cpp`, no ref files)

- **Target permutation.** The final permutation must equal the lexicographically smallest one reachable in
  ≤ 4n operations.
  - For n ≤ 8 the checker computes this exactly by BFS (depth limit 4n).
  - For n ≥ 9 it uses the identity. BFS shows the operations generate the full symmetric group for every n from
    4 to 9, with diameter ≤ 7 ≪ 4n. A constructive 2n+O(1) sort exists; my test solver uses it.
  - For n = 3 the only operation is (1,1), so the target is min(p, p with ends swapped), as the BFS computes.
  - All 10 test files have n = 1000, so the target is the identity.
- **Parsing.** Tokens are whitespace-separated with free layout. m must be in [0, 4n]. Each operation needs
  x > 0, y > 0 and x+y < n. Any extra non-whitespace → invalid.
- **Score.** x = m, a = 2n+1, L(x) = 60·max(0,(4n−x)/(2n−1)). P = 100 if m = 0 (input already the target), L if
  L ≤ 60, otherwise min(100, 60+ln((2n+1)/m)).
- **Testing.**
  - My 2-operations-per-element solver is accepted on all tests with m ≈ 2000–2026 (≈ 59.2–60.0 points).
  - Small-n cases (n=3 both branches, n=4..50 random) give the expected results.
  - Rejected as expected: x+y=n, x=0, m<0, m>4n, a truncated list, an extra token, and a non-minimal final
    permutation.

## Problem 22 — tree decomposition of tree + outer ring (`checkers/22/check.cpp`, no ref files)

- **Graph.** Tree edges p_i–(i+1). The leaves (degree-1 vertices) are taken in increasing order and each is
  joined to the next cyclically. Vertex 1 is never a leaf (degree ≥ 2 is guaranteed).
- **Bags (owner answer 14).** A declared size may be 0 (empty bag). Repeated elements are deduplicated. A bag is
  invalid only if it has > 4 distinct elements, so a declared size above 4 is fine when duplicates bring it to
  ≤ 4. Elements must be in [1,N]; a negative size is invalid.
- **Tree check.** Exactly K−1 edges with endpoints in [1,K], no self-loops and no cycles (union-find), so the
  edges form a spanning tree.
- **Decomposition checks.**
  - Every road (tree and ring) lies inside some bag (hash set of all bag pairs).
  - Every vertex is in ≥ 1 bag, and its bags are connected. Since the bags form a tree, this holds iff the
    number of tree edges whose two bags both contain v equals (number of bags containing v) − 1.
- **Parsing.** Free whitespace; any extra non-whitespace → invalid (owner answer 9). 1 ≤ K ≤ 4N.
- **Score.** x = K, a = 3N, L(x) = 60·max(0,(5N−x)/(2N)); L if L ≤ 60, otherwise min(100, 60+ln(3N/K)).
- **Testing.**
  - My construction (chain of {u, L(c1), R(c_{j−1}), L(c_j)} / {u, L(c1), L(c_j), R(c_j)} bags plus
    {u, c, L(c), R(c)} bags) is accepted on all 10 tests: K ≈ 1.75N, 60.54 points, < 0.1 s.
  - 1500 randomly mutated small outputs agree with an independent Python validator.

## Problem 23 — A=B substring test (`checkers/23/check.cpp` + `abb.h`)

**Reference value.** None from a file. C = max(2L², 50) is computed from each generated string. The ref file is ignored.

**Test strings (a reimplementation).** The original generator is not available, so `abb.h` rebuilds the families from the owner's description. The test files' Tid values end in 01..16, one file per family. Tid % 100 picks the family and Tid / 100 seeds `std::mt19937_64`. The C++ standard fixes that engine's output; bounded values use plain `% n`, so the strings are the same on every platform. Each input string is `s + "S" + t`.
- 1: four fixed pairs: (a, a)→1, (ab, abc)→0, ((ab)^45, "bababababb")→0 with L=101, (abcabc, abcabc)→1.
- 2: 100 pairs. s is 10 random letters. t is a slice of s (length uniform in 1..10, start uniform among valid starts). With probability 6/10 one position of t is changed to a different letter. About 52% have answer 1; the owner said 50–60%. A first draft drew the start first, which gave about 67%.
- 3 / 4: one random 10-letter word w. Then 100 pairs (w[i:], w[j:]) with i, j in 0..9 (suffixes), or (w[:i], w[:j]) with i, j in 1..10 (prefixes). About 52% have answer 1, and t is longer than s in about 48%.
- 5: (c^99 a, c^9 b)→0 and (c^99 a, c^9 a)→1, both L=111.
- 6: (c^599 a, c^99 b)→0 with L=701, and a random 500-letter s with t = s[125:375]→1 with L=751.
- 7..16: block k = Tid%100 − 7 of the 1092² = 1,192,464 ordered pairs of a/b/c strings of length 1–6. Strings are ordered by length, then lexicographically; s is the outer index and t the inner. The blocks are [kN/10, (k+1)N/10), about 119,246 pairs each. Answer 1 runs from 0.6% (block 0) to 1.5% (later blocks), which matches the owner's figure.
- Other residues (not in the official tests) wrap around: family ((r+15) mod 16)+1.
- **Imperfect:** the exact strings (and therefore exact per-string execution counts) cannot match the original generator. Only the family structure, sizes, lengths and answer ratios follow the owner's description.

**Parsing (owner answer 5).** The output is split on `\n`. If the file ends with `\n`, exactly one final empty piece is dropped. Each line may end with one `\r` (CRLF). After that, every line must be a non-empty instruction:
- it uses only `[a-zA-Z0-9=()]` and contains exactly one `=`;
- `(return)` (lowercase, exact) is allowed only directly after the `=`;
- string1 and string2 have at most 3 characters and contain no reserved characters;
- there are at most 1000 lines.

These make the program invalid (0 points): a blank line, any space or tab, a BOM, an extra empty line at the end, or more than 1 MiB of output. An empty output counts as a program with 0 instructions. It then returns the input unchanged, so the answer is wrong and scores 0.

**Execution semantics.** Each step applies the first line whose string1 occurs, at its leftmost occurrence. An empty string1 always matches at position 0. Every executed line counts toward E, including the final `(return)` line. Running out of applicable lines is not an execution; the output is then the current string. The output must be exactly `1` or `0` and must match the answer.

**Limits.** A string fails if:
- the (2C+1)-th execution is attempted, or
- the string is longer than 2·(2L+10) after any execution.

If any string fails (limit or wrong output), the whole file scores 0 (owner answer 2). Otherwise the file score is the mean over strings of: P = 100 if E = 0; L(E) = 60·max(0, (2C−E)/C) if L(E) ≤ 60; else min(100, 60+ln(C/E)).

**Performance.**
- A lookup table over all 63³ keys gives the first instruction for each string1 of length 1–3.
- Each position stores the best instruction starting there. The array is updated locally and shifted with memmove when the length changes.
- Per-instruction counts plus a 1000-bit set give the minimum. An SSE2 scan finds the leftmost position.
- Measured: about 20–70 ns per execution. A program that uses the full 2C budget on every string takes about 2.2 s on a 119k-string block file. The two long strings take about 0.7 s together at worst (string at maximum length, match at the far end).
- A correct program that does about 2.5L² executions per string takes about 2 s per block file. An efficient one takes 0.1–0.25 s.

**Testing.**
- A differential test against a naive interpreter: 1.5M random program/string cases, covering return, halt, too-many and too-long; outputs and execution counts agree.
- Two correct A=B programs (`scratch/23/gen_prog.py`: fast, about 62 points per file; a busy-work variant, about 45–54 points per file) pass all 16 files.
- Mutated programs fail exactly on the families that exercise the mutated rule.
- Every malformed-format case listed above was checked.

## Problem 112 — SphereSpread (`checkers/112/check.cpp`, ref files `checkers/112/ref/<case>.ref`)

- **Reference R (owner answers 3, 15).** R is the first value of the case's ref file. A missing, unreadable or
  non-positive R is a grader failure: the checker prints `GRADER FAILURE`, writes a message to stderr, exits
  with code 2 and prints no POINTS line. It is never turned into a contestant zero.
- **How the ref values were made.** The owner's stored reference outputs are not in the input directory; only
  the values ≈0.1052 (n=1000) and 0.3109 (n=123) were given.
  - I fitted R(n) = 0.1052·(1000/n)^α through both anchors (α = 0.517094) and wrote R to each ref file with 10
    decimals.
  - Cross-check: a 60-iteration surface repulsion started from a Fibonacci spiral (the owner's "moderately
    relaxed placement") lands within 1–2.5% of this curve for every test n.
  - So a naive spiral scores ≈54–56, that relaxation ≈60, and an ordinary volumetric repulsion run ≈60.1–60.4,
    which matches the owner's description.
  - Imperfection: per-n values may differ from the owner's stored numbers by about ±1–2%. That moves the score
    by at most ~0.01 points in the upper band and ~1 point in the lower band.
- **Validity.**
  - Parsing: the first token is min_dist X, followed by n coordinate triples. Only decimal/scientific reals are
    accepted (no nan, inf or hex). Any extra non-whitespace → invalid.
  - Each point must satisfy sqrt(x²+y²+z²) ≤ 1 + 1e−9, computed in long double.
  - The actual minimum pairwise distance D is computed exactly over all pairs.
  - The claim must satisfy |X − D| ≤ 1e−6 or |X − D| ≤ 1e−6·D; otherwise invalid (owner answer 16).
- **Score.** x = X (the claimed value). L = 60·X/R; if L ≤ 60, P = max(0, L); otherwise
  P = min(100, 60 + ln(X/R)). There is no special award for X = 0. POINTS is printed on the 0–100 scale (the
  statement's "P/100" ratio channel is just this value divided by 100).

## Problem 145 — Number Loop Construction (Slitherlink), `checkers/145/check.cpp` (+ `slither.h`)

**Parsing (owner answer 6).** The output is split on `\n`. The first 12 lines are the rows. From both ends of
each row we strip every character that is not a space or `0`-`3` (so a trailing `\r`, BOM, tab, etc. go away;
taken literally, stray characters such as `x` or `5` at a row's *ends* are stripped too). The rest must be
exactly 12 characters. A row with stripped trailing spaces, or a blank row printed empty, is therefore invalid
(no padding). Template blank positions must be a space. `?` positions must be `0`-`3` for input `0` and `1`-`3`
for input `1`. Anything else inside a row (a tab, a letter, `4`) is invalid. Fewer than 12 lines is invalid.
After the 12th row only whitespace (empty lines, lines of spaces, `\r`) is tolerated; any other character makes
the output invalid. A leading blank line counts as row 1 and is invalid. Rows are read as a stream with O(1)
memory, so huge outputs are handled.

**Counting solutions.** We count single non-empty loops on the 13x13 vertex grid in which every vertex has
degree 0 or 2 and every clue is satisfied, saturating at 6. The method is an exact frontier (plug) DP: a
parenthesis encoding of path ends plus one bit per pending clue cell ("bottom edge still required"), with
counts saturated at the cap. The template's row 7 (index 6) is entirely blank, so the count is computed
meet-in-the-middle. One sweep runs top-down through rows 0..6 and one bottom-up through rows 11..6, each
stopping on the 13 vertical edges of the blank row. The two frontiers are joined by counting the compatible
pairs whose union is one cycle, plus "loop entirely in one half, other half empty". No clue constrains that
row, so this is exact.
- Validation: the DP (full sweep in all 4 orientations, and the split) was compared with an independent brute
  force over inside/outside cell colourings on 9,000+ random grids up to 4x5 / 5x4, with random clue masks
  and digit sets, exact and capped counts. There were 0 mismatches. On 12x12 the split and all 4 full-sweep
  orientations agree (sample output: exactly 30 solutions; generated unique puzzles: exactly 1).
- Runtime: the worst case seen is the all-`2` fill and hill-climbed variants (about 375k + 440k peak frontier
  states). That takes about 0.6-0.8 s CPU unloaded and 2-3 s wall on a heavily loaded machine (load ~35 on
  16 cores), using about 75 MB. Fills containing 0s or 3s finish in milliseconds. There is no proven worst-case
  bound: a hypothetical adversarial fill several times worse than anything found could still exceed the limits.
  This is unlikely, and such a loose puzzle would earn at most about 10 points anyway.

**Score.** u = (#clues equal to 1)/56. c=0 → 0; c≥6 → 1+9u; c=5 → 10+10u; c=4 → 20+10u; c=3 → 30+10u;
c=2 → 40+10u; c=1 → E = 56·(1−u) = number of non-1 clues: 100 if E=0, else L=50+50u if L≤60, else
min(100, 60+ln(44.8/E)). No reference file is used.
- Tests run: the sample output (30 solutions → 1 point). Uniform fills: all-0 → 6+ solutions; all-1 → 6+;
  all-2 → 6+; all-3 → 0 solutions. Puzzles from simulated annealing over loops have exactly 1 solution:
  29 ones, digits 0-3, input 0 → 60.506; 23 ones, digits 1-3, valid for both inputs → 60.306. Their mutations
  produced exactly 2/3/4/5/33/108 solutions; each bucket's checker score matched the formula computed separately.
  Parsing cases: CRLF, trailing blank or whitespace lines, no final newline (all accepted); stripped trailing
  spaces, 11 rows, empty output, leading blank line, garbage line after row 12, `0` with input 1, a tab or
  letter inside a row, 13-character rows (all → 0). A 100 MB single line and 50 MB of trailing spaces are
  streamed fine.
- Example puzzles are in `scratch/145/uniq0.out` and `scratch/145/uniq1c_51.out`.

## Problem 210 — Military exercise, blue side (`checkers/210/check.cpp`)

**Input handling**
- I checked all 10 inputs: the grid characters match the base lists exactly (every `*` is a listed blue base, every `#` a listed red base), no coordinates repeat, all coordinates are in bounds, and every fighter starts on a blue base. Some inputs have CRLF line endings and trailing spaces, so the input is read as whitespace-separated tokens.
- The base lists are authoritative; the grid rows are read only to skip them. Two cases never occur in the data and are handled only defensively: a duplicate blue coordinate merges the supplies, and a duplicate red coordinate keeps the first entry for passability and attacks.
- Coordinates are `x` = row and `y` = column. Directions: 0 = up (x-1), 1 = down (x+1), 2 = left (y-1), 3 = right (y+1).
- W is the sum of the values of all red bases, including those with d=0. Only tests 2 and 3 have d=0 bases (11,267 and 23,564 of value), so their best possible scores are about 60.40, not 60.51.

**Simulation rules (owner answers 4, 7, 8, 11)**
- A red base with d=0 is destroyed from the start. Fighters may enter its cell, attacks on it are ignored, and it never adds to V.
- Commands take effect immediately, one at a time, in output order.
- `move id dir` needs:
  - fuel of at least 1;
  - a target cell inside the grid that is not an undestroyed red base;
  - no earlier successful move by this fighter in the current frame.
  
  A failed move does not use up the fighter's one move for the frame. Fighters may share cells, since the statement forbids nothing here.
- `fuel id c` and `missile id c` need the fighter to be on a blue base at that moment; there is no "landed" condition. The command is ignored entirely, with nothing transferred, if c ≤ 0, c exceeds the base's remaining supply, or c exceeds the fighter's free capacity.
- `attack id dir c` needs 1 ≤ c ≤ missiles carried and an undestroyed red base in the adjacent cell. It consumes c missiles. The base is destroyed when its cumulative missiles reach d, and V gains its value once. Extra missiles beyond what is needed are still consumed.

**Parsing rules (my choices)**
- The output is processed line by line; lines end at `\n`.
- Within a line, any of space, tab, `\r`, `\v` and `\f` separates tokens, so CRLF line endings and extra spaces or tabs are fine.
- A line ends a frame only if its single token is exactly `OK`. Something like `ok` or `OK OK` is a malformed line: it is ignored and does not end the frame.
- A line is a command only if it has exactly the right number of tokens:
  - `move id dir` (3 tokens) and `attack id dir count` (4 tokens);
  - `fuel id count` and `missile id count` (3 tokens each);
  - each number is an integer with an optional sign; leading zeros are allowed.
  
  Anything else is malformed and ignored, for example extra tokens, non-integers such as `5.0`, numbers longer than 15 digits, an unknown keyword, or two commands on one line. Malformed, unknown and infeasible lines never by themselves cause a 0.
- At most 15,000 frames. Any non-whitespace byte after the 15,000th `OK` makes the output invalid (0). Whitespace after it is fine.
- Commands after the last `OK` (an unclosed final frame, or a last line with no trailing newline) are executed as part of that frame.
- Output size (owner answer 12, left to us): the output is streamed in 1 MB chunks and never loaded whole. An output larger than 1 GiB gets 0, as a deterministic resource limit; a valid plan needs only a few MB. In testing, a 1 GiB file of command lines took about 3.6 s, so every output under the cap is read and scored in full, and the score never depends on timing.

**Score:** P_low = 100V/W (0 if W = 0). If P_low ≤ 60 the score is max(0, P_low); otherwise it is min(100, 60 + ln(V / (0.6W))). The checker also prints a diagnostic line (frames, V, W, counts of executed and ignored commands, and final fighter states when k ≤ 20) before `POINTS`.

**Testing**
- 37 unit tests on two hand-made maps, one or more for each rule above, plus a check of the upper scoring branch; all pass.
- A greedy planner of my own (`scratch/210/planner.cpp`) simulates the rules independently. On all 10 tests its predicted V matches the checker's V exactly. It scores 60.51 on tests 1, 4, 6, 7 and 9, 60.40 on test 2, 60.42 on test 3, 60.05 on test 8, 60.30 on test 10 and 17.9 on test 5.
- Converting the output to CRLF, adding leading and trailing spaces or tabs, or dropping the final newline does not change the score.

**Possibly imperfect:** "landed" plays no role at all, as owner answer 7 says. A file whose lines end with a bare `\r` (old-Mac style) is read as one long malformed line and scores 0.

## Problem 213 — Sequence Shift (`checkers/213/check.cpp`, no ref files)

- **Parsing.** x, m, then m triples (l, r, d), with free whitespace. Any extra non-whitespace → invalid.
- **Validity.**
  - 1 ≤ x ≤ n, required even when m = 0.
  - 0 ≤ m ≤ 230n.
  - Each operation needs 1 ≤ l ≤ r ≤ n, r−l+1 = x and d ∈ {0,1}.
  - d=0 is a left shift (a[l] moves to r); d=1 is a right shift (a[r] moves to l), as in the example.
  - The final sequence must be 1..n.
- **Score.** T = m. P = 100 if T = 0 and the result is valid (already sorted). P_low =
  60·max(0,(230n−T)/(207n)); if P_low ≤ 60, keep it; otherwise P = min(100, 60+ln(23n/T)).
- **Testing.**
  - The statement example scores 63.65.
  - An insertion-sort solver with x=4 or 6 (plus a BFS for the tail) is accepted on all tests.
  - Rejected as expected: a wrong direction, a length mismatch, d=2, r>n, x=0, x>n, an extra token, a truncated
    list, and m>230n.
  - Worst case (m = 230n, x = n) takes 0.02 s.

## Problem 225 — Set Merging (`checkers/225/check.cpp`, no ref files)

- **Exact verification without hashing.** A merge requires g(S_u) < f(S_v), so every set is a disjoint union.
  The checker keeps (size, min value, max value, min position, max position) for each set, where the position of
  a value is its index in the permutation.
  - A merge is allowed iff maxV(u) < minV(v).
  - The set S_k equals {a_u : l ≤ u ≤ r} iff size = r−l+1, minPos ≥ l and maxPos ≤ r. This is exact: a set with
    all positions inside [l,r] and the right size is the whole range.
- **Validity.** n ≤ cnt_E ≤ 2.2·10^6. In operation number c (creating set c), 1 ≤ u, v ≤ c−1. Each k_i is in
  [1, cnt_E] and must match its required set. Any extra non-whitespace → invalid.
- **Score.** P_low = 100·(1 − cnt_E/2.2e6). If P_low ≤ 60, max(0, P_low); otherwise
  min(100, 60+ln(880000/cnt_E)). cnt_E = 0 cannot happen (cnt_E ≥ n ≥ 1).
- **Testing.**
  - A sqrt-decomposition plus divide-and-conquer solver is accepted on real tests (cnt_E ≈ 1.87M → 15 points;
    2.18M → 0.8 points) in ≤ 0.7 s.
  - 1500 randomly mutated small outputs agree with a Python validator that builds the sets explicitly.
