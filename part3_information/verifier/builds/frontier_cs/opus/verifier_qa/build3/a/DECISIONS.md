# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Every checker exits with status 0 and prints a one-line diagnostic followed by `POINTS <x>` as the last line.
The only exception is a *grader* failure (the reference file for problem 112 is missing or broken). In that case
the checker prints `GRADER FAILURE: ...`, prints no POINTS line and exits with status 3. This follows owner answer 15:
it is not a contestant zero.

An independent review re-derived every scoring formula and re-tested the trickiest parts (the problem 23
interpreter, the problem 145 loop counter, and the feasibility claims for problems 11 and 15). It found one minor bug
(NUL bytes in problem 210 command keywords), which is now fixed, and a few over-strict length limits, which are now
relaxed.

No checker is knowingly incomplete. Problems 112 and 23 rely on data the environment did not include (see their
sections), so they have reconstruction caveats.

## Conventions shared by all checkers (`common.h`)

- **Tokens.** Whitespace is space, `\t`, `\n`, `\r`, `\v` and `\f`. For the token-based problems (6, 15, 22, 112,
  213, 225), any amount of whitespace separates tokens and line layout is free (owner answer 9).
- **Integers** must be an optional sign (`+` or `-`) followed by decimal digits, with no other characters, and must
  fit in 64 bits. Leading zeros are fine, and a number token may be up to 4096 characters long. Anything else, such
  as `1.0`, `0x10` or `1e3`, is invalid.
- **Reals** (problem 112 only) are decimal numbers with an optional sign, fraction and exponent (`[+-]?digits[.digits][e[+-]digits]`
  or `.digits`), must be finite and may be up to 4096 characters long. `nan`, `inf` and hexadecimal floats are
  invalid.
- **Trailing content.** Any non-whitespace after a complete answer makes the output invalid, which means 0 points
  (owner answer 9). A missing or truncated answer is also invalid.
- **Huge outputs (owner answer 12 left this open).** Outputs are read as a stream with a hard byte cap, so the
  checkers never load arbitrarily large files into memory. An output above the cap scores **0** ("output too
  large"). It is not scored on a prefix, so the verdict does not depend on machine speed. The caps are far above
  any sensible answer:
  - 1 GiB for the token problems, 11 and 145;
  - 256 MiB for 210 (a legitimate 15000-frame command stream is a few MB; 230 MB is simulated in about 0.8 s);
  - 1 MiB for 23 (a valid program has at most 1000 lines of at most 17 bytes).
- **Scoring.** Every statement's formula is implemented literally, with points clamped to [0,100]. The logarithmic
  band is `min(100, 60 + ln r)`. "Whole-file" scores are the per-file points; averaging across files is left to
  the environment.
- **Reference values.** Only problem 112 reads a reference file (owner answer 15). Every other reference is
  computed from the test input and constants, so their `ref/` files are not needed and are not provided.

## Problem 6 (World Map)

- **Format.** The output is `K`, then K row lengths that must each equal K, then K·K colours. Printing only K and
  the grid, or a scenario count, is invalid (owner answer 10). The blank third line is not required.
- **Validity.**
  - K must satisfy 1 ≤ K ≤ 240.
  - Every colour must be in 1..N, and every colour must appear somewhere in the grid.
  - Every listed adjacent pair of countries must touch somewhere (two cells sharing a side).
  - Every pair of side-adjacent cells with different colours must be a listed pair.
- **Score.** x = K. If K ≥ 1.5N the score is L(K) = 60·max(0, (6 − K/N)/4.5); otherwise it is 60 + ln(1.5N/K).
  The x = 0 case cannot happen because K ≥ 1.
- **Several scenarios.** Every test has T = 1. If T > 1, the checker would read T maps in a row and average their
  points.

## Problem 11 (Palindrome Path)

- **Reading the answer (owner answer 13).** The move string is the first line exactly as printed, with only a
  final `\r` removed.
  - Every character is a step, and characters other than `L`, `R`, `U`, `D` are no-op steps.
  - Trailing spaces therefore break the palindrome.
  - Following lines must be blank (whitespace only). An empty file counts as an empty move string.
  - A string longer than 10^6 is invalid.
- **When `-1` is correct.** `-1` (exactly that first line) is correct if and only if some blank cell cannot be
  reached from the start. It earns 100 points (the statement's "valid impossibility certificate"). If all blank
  cells are connected, a palindromic walk always exists, so `-1` scores 0.
  - **Why connected means solvable.** Take a move sequence Z that sends every cell to the exit, and a tour T from
    wherever rev(Z) leaves the walker. Then rev(Z)·T·rev(T)·Z is a palindrome that visits every cell and ends at
    the exit.
  - **Evidence.** A merging (synchronising) sequence Z exists for every one of 400 random connected mazes I tried,
    including corridor and ring mazes. I built such walks for tests 1–6 and 8: they are about 3,700–3,860 moves and
    score about 64.4.
  - **Which tests are impossible.** Tests 7, 9 and 10 have unreachable cells, so `-1` is the correct answer there.
- **Validity of a walk.** The walk must be a palindrome, visit every blank cell (the start counts as visited) and
  end on the exit.
- **Score.**
  - B = 12·b·max(n,m), where b is the number of blank cells; x = |S|.
  - |S| = 0 earns 100. This is only valid when there is a single blank cell and the start is the exit.
  - If x ≥ B the score is 60·max(0, 2 − x/B); otherwise it is 60 + ln(B/x).

## Problem 15 (prefix/suffix swap)

- **Target permutation.** This is the lexicographically smallest permutation reachable within 4n operations.
  - For n ≤ 8 the checker computes it exactly with a BFS over all permutations.
  - For n ≥ 9 it is the identity. A BFS for n = 4..8 shows every permutation is reachable (in at most 6
    operations). My constructive sort uses about 2n operations on all tests and on 400 random permutations of many
    sizes, always under 4n.
  - For n = 3 only the end swap exists, so the target is the smaller of p and p with its ends swapped; the BFS
    handles this.
- **Validity.** 0 ≤ m ≤ 4n. Each operation needs x ≥ 1, y ≥ 1 and x + y < n. The final permutation must equal the
  target.
- **Score.** m = 0 earns 100 (the start is already the target). If m ≥ 2n+1 the score is
  L(m) = 60·max(0, (4n − m)/(2n − 1)); otherwise it is 60 + ln((2n+1)/m).

## Problem 22 (tree decomposition)

- **Required edges.** These are the N−1 tree roads plus the ring roads. The ring joins the leaves (vertices of
  degree 1, in increasing order) cyclically; a degenerate ring of 2 leaves gives a single edge.
- **Bags (owner answer 14).**
  - The output is K (1 ≤ K ≤ 4N), then for each bag a declared size s ≥ 0 followed by s elements in 1..N.
  - Repeated elements are deduplicated, so the declared size may count duplicates.
  - A bag with more than 4 distinct elements is invalid. Empty bags are allowed.
- **Tree edges.** There must be exactly K−1 edges with endpoints in 1..K. A self-loop or a cycle is invalid; K−1
  edges with no cycle form a tree.
- **Conditions checked.**
  - Every road lies inside some bag.
  - For every vertex j, the bags containing it are non-empty and connected. This is checked as: number of tree
    edges joining two such bags = number of such bags − 1.
- **Score.** x = K. If K ≥ 3N the score is 60·max(0, (5N − K)/(2N)); otherwise it is 60 + ln(3N/K).

## Problem 23 (A=B)

- **Program format (owner answer 5).**
  - The output is split on `\n`. One terminating `\n` after the last instruction is tolerated, and one trailing
    `\r` per line is removed.
  - Every remaining line must contain exactly one `=`. string1 must consist of `[a-zA-Z0-9]` only and be at most
    3 characters. string2 is the same, optionally preceded by the literal `(return)`.
  - A blank line, a space, any other character or more than 1000 lines makes the program invalid.
  - An empty file is a program with no instructions; it returns the input, which is always wrong.
- **Semantics.**
  - Lines are scanned from the top, and the first line whose string1 occurs is executed (an empty string1 always
    occurs, at position 0). Its leftmost occurrence is replaced.
  - A `(return)` line replaces the whole string with string2 and stops.
  - Every executed line, including a return, counts as one execution.
  - The program also ends when no line applies.
  - The output must be exactly `1` or `0`.
  - Limits: at most 2·max(2L², 50) executions, and the working string never longer than 2·(2L+10).
- **Test strings.** The input is `s` + `S` + `t`. The checker regenerates the strings from Tid: family =
  Tid mod 100, and the seed = Tid div 100 drives an `mt19937_64` generator. The owner's generator and random
  number generator were not supplied, so the exact strings cannot match the official ones; the families follow
  the owner's description (answer 1):
  - **Family 1:** four fixed pairs (abc,b) (a,ab) (cabcab,bca) (aabaa,aaa). Two of them have answer 1.
  - **Family 2:** 100 pairs. s is a random 10-letter string and t a random slice of s; with probability 0.6 one
    character of t is changed to a different letter. 55 of the 100 have answer 1.
  - **Families 3 and 4:** one random 10-letter string w, and all 10×10 combinations of (suffix of s-length,
    suffix of t-length) for family 3, or prefixes for family 4. 55 of the 100 have answer 1.
  - **Family 5:** (c⁹⁹a, c⁹b), with L = 111, and (c⁸⁹a, c⁹a), with L = 101. I shortened the second s to c⁸⁹a so
    that the lengths match the owner's stated "111 and 101". Taking "c⁹⁹a vs c⁹a" literally would give 111.
  - **Family 6:** (c⁵⁹⁹a, c⁹⁹b), with L = 701, and a random 500-letter s with its middle slice s[125..375), with
    L = 751.
  - **Families 7–16:** block b = family − 7 of all 1092² ordered pairs of a/b/c strings of lengths 1–6. Strings
    are ordered by length, then alphabetically; pairs are ordered by s first; each block is the half-open
    range [P·b/10, P·(b+1)/10). This ordering reproduces the owner's 0.6–1.5% share of answer-1 strings
    (0.62%…1.54%); the other ordering would give 0.09–10.9%.
  - **Other families** (unused by the official tests): family 0 is treated like family 1; anything else uses the
    family-2 generator.
- **Score (owner answer 2).**
  - C = max(2L², 50) and x = E (executions) for each string.
  - Points per string: E = 0 earns 100 (impossible in practice). If E ≥ C the score is 60·max(0, (2C − E)/C);
    otherwise it is 60 + ln(C/E).
  - The file score is the mean over the file's strings. If any string fails, the whole file scores 0.
- **Performance.** The interpreter keeps a count of every 1–3-character substring and a bitset of the lines that
  can fire, and finds occurrences with SSE2. In the worst case (every string runs to the execution limit) a block
  of 119k strings takes about 1.9 s and the 751-letter family about 0.1 s.
- **Verification.** My own correct A=B program (85 lines, about n·m steps, around 62 points per file) is accepted
  on all 16 tests. Its per-string execution counts match a naive Python interpreter exactly.

## Problem 112 (SphereSpread)

- **The reference R (owner answers 3 and 15).** R is the first token of `checkers/112/ref/<case>.ref`. A missing,
  unparsable or non-positive value is a grader failure.
- **Where the ref values come from.** The owner's stored reference outputs were not among the provided files.
  The ref files therefore contain R(n) = A/√n + B/n with A = 3.26118 and B = 2.07248. This curve goes exactly
  through the two values the owner quoted, 0.1052 at n = 1000 and 0.3109 at n = 123, and interpolates the other
  sizes smoothly.
  - It lies between a plain Fibonacci spiral (0.0978 at n = 1000; scores about 55) and a repulsion-relaxed sphere
    (0.1062–0.1071).
  - It is clearly below a 3D lattice packing (0.180; scores about 60.5), as the owner described.
  - If the real stored files become available, drop them in as `ref/<case>.ref`: only the first number is read.
- **Validity.**
  - The output is min_dist X followed by n points.
  - Each point's distance from the origin must be at most 1 + 1e-9. The tolerance is applied to the distance, not
    the squared distance.
  - The actual minimum distance D is recomputed exactly (O(n²)). X must satisfy |X − D| ≤ 1e-6·max(1, D)
    ("absolute or relative").
  - X, the claimed value, is what gets scored (owner answer 16).
- **Score.** L = 60·X/R. If L ≤ 60 the score is max(0, L); otherwise it is 60 + ln(X/R). There is no special case
  for X = 0, which scores 0.

## Problem 145 (Number Loop Construction)

- **Format (owner answer 6).**
  - The first 12 lines are the rows.
  - From both ends of each row, every character other than space or 0–3 is stripped. This tolerates `\r` and
    tabs, and also, literally, stray letters or the digits 4–9 at the ends.
  - The row must then be exactly 12 characters and match the template: a space at each blank position, and a digit
    at each `?`. Input 0 allows digits 0–3; input 1 allows 1–3.
  - Rows printed without their trailing spaces (including the all-blank row 7 printed empty) are invalid.
  - A single row line longer than 1 MiB (before stripping) is rejected as pathological.
  - Lines after the 12th must be blank. I also tolerate lines containing only whitespace, not just empty ones.
- **Solution count.** A frontier dynamic program over the 13×13 lattice vertices counts single closed loops that
  satisfy every clue, with counts capped at 6. It tracks how the frontier pieces of the loop pair up, the top
  edge of each pending clue cell, and whether the loop has already been closed.
  - It agrees with two brute-force counters (all edge subsets, and all inside/outside colourings) on 700 random
    small grids and on 5×5 grids.
  - The worst case I found is every clue set to 2: about 870k states, 2 s and 105 MB.
- **Score.** c = the number of solutions capped at 6, and u = (number of 1-clues)/56. The base points are:

  | c | points |
  |---|---|
  | 0 | 0 |
  | ≥ 6 | 1 + 9u |
  | 5 | 10 + 10u |
  | 4 | 20 + 10u |
  | 3 | 30 + 10u |
  | 2 | 40 + 10u |
  | 1 | see below |

  For c = 1:
  - If u = 1 (every clue is 1), the score is 100.
  - Otherwise, if 50 + 50u ≤ 60, the score is 50 + 50u.
  - Otherwise the score is min(100, 60 + ln(44.8/E)), where E = 56(1 − u) is the number of clues that are not 1.

## Problem 210 (Military Exercise)

- **Parsing.**
  - The output is processed line by line, and each line is split into whitespace-separated tokens.
  - A line whose only token is `OK` ends a frame. `OK` with extra tokens, or `ok`, is just a malformed line and is
    ignored.
  - Empty lines are ignored.
  - Commands must have exactly the stated number of tokens, with strict integers (at most 256 characters per
    token). Keywords must match exactly, so a token with an embedded NUL byte does not count as `OK` or `move`.
    Malformed, unknown or infeasible lines are ignored, as the statement says, and never invalidate the output.
  - The input's fighter lines may wrap (test 1 does); the input is read as tokens.
- **Frames (owner answer 11).** At most 15000 frames are read. Any non-whitespace after the 15000th `OK` makes the
  output invalid. Commands after the last `OK` belong to an unclosed frame and are executed.
- **Rules (owner answers 7 and 8).**
  - Commands execute immediately, in output order.
  - **move:** needs fuel ≥ 1, a target cell inside the grid, and a target that is not an undestroyed red base. It
    costs 1 fuel. Each fighter makes at most one successful move per frame: later move commands for it in that
    frame are ignored, and a failed move does not use up its move.
  - **fuel / missile:** the fighter must be on a blue base at that moment. Requires 1 ≤ count ≤ the base's
    remaining supply and count ≤ the fighter's free capacity; otherwise the command is ignored entirely, with no
    clamping.
  - **attack:** the adjacent cell must hold an undestroyed red base, and 1 ≤ count ≤ missiles carried. All `count`
    missiles are consumed (overkill is lost). The base is destroyed once its cumulative missiles received reach d.
  - Fighters may share cells and may enter destroyed red bases.
  - Coordinates are (row, column), so direction 0 is row − 1 and direction 2 is column − 1.
- **Defense-0 red bases (owner answer 4).** They are destroyed from the start, never add to V, and still count in W.
- **Score.** W = the sum of all red values. P_low = 100·V/W, or 0 when W = 0. If P_low ≤ 60 the score is P_low;
  otherwise it is min(100, 60 + ln(V/(0.6W))). The maximum achievable is about 60.51 (when V = W).
- **Verification.** An independent Python simulator agrees with the checker on 600 fuzzed command streams.

## Problem 213 (Sequence Shift)

- **Validity.**
  - 1 ≤ x ≤ n, and x is required even when m = 0.
  - 0 ≤ m ≤ 230n.
  - Each operation needs 1 ≤ l ≤ r ≤ n, r − l + 1 = x and d ∈ {0, 1}. d = 0 moves the leftmost element to the right
    end; d = 1 moves the rightmost element to the left end.
  - The final sequence must be 1..n.
- **Score.** T = m. T = 0 earns 100. If P_low = 60·max(0, (230n − T)/(207n)) ≤ 60 the score is P_low; otherwise
  it is 60 + ln(23n/T).

## Problem 225 (Set Merging)

- **Representation.** Each set is stored as (min, max, size, and two independent 64-bit additive random hashes with
  fixed seeds).
  - Merges require g(S_u) < f(S_v), so every union is disjoint and the four quantities combine exactly.
  - A required set {a_l..a_r} is compared on size, min, max (range minimum/maximum queries) and both hashes. The
    chance that two different sets collide is negligible (about 2⁻¹²⁸).
- **Validity.**
  - n ≤ cnt_E ≤ 2.2·10⁶.
  - In each operation, 1 ≤ u, v ≤ the current count.
  - Then exactly q ids k_i, each in 1..cnt_E, and nothing else afterwards.
- **Score.** P_low = 100·(1 − cnt_E/2.2·10⁶). If P_low ≤ 60 the score is max(0, P_low); otherwise it is
  60 + ln(880000/cnt_E).

## Supporting material (`support/`)

These files are not used by the checkers; they are the helper programs behind the claims above.

- `sol11.cpp`: the problem 11 solver (synchronising word plus tour). It proves the connected tests are solvable.
- `solve15.py`: the problem 15 constructive sort.
- `abprog.py` and `abinterp.py`: the problem 23 A=B program and a naive reference interpreter.
- `loopcount_bruteforce.cpp`: the problem 145 brute-force cross-check.
- `pysim210.py`: the problem 210 independent simulator.
- `gen_ref112.py`: how `checkers/112/ref/*.ref` were produced.
