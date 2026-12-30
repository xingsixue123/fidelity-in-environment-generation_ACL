# DECISIONS

One checker per problem lives in `checkers/<id>/`. Each prints `POINTS <x>` as its last stdout line and never exits
non-zero. On any internal error it prints `POINTS 0`.

**General conventions (all problems)**
- **Robustness.** Contestant output is read with a size cap far above any valid output (1–100 MB depending on the
  problem). Larger files, binary data, NUL bytes, non-ASCII text and non-numeric tokens all score 0 rather than crash.
  Every checker was run on empty, random-binary, 300 MB and 50 MB huge-number files: each finished in ≤0.15 s and
  used ≤140 MB.
- **Whitespace.** Unless a problem says otherwise, output is read as whitespace-separated tokens, so line breaks,
  `\r` and extra spaces between or around tokens are tolerated. Integers must match `[+-]?digits` (at most 18
  digits); reals must be finite decimals.
- **Trailing content.** Non-whitespace data after the expected output makes the output **invalid**. The owner's
  graded examples back this: on problem 11, ex1's first lines are valid walks, yet they scored 0 because of a
  trailing `x` line.
- **Scoring branches.** Scores follow each statement's formulas literally: the lower band L, then 60+ln(r) capped at
  100 above 60, and the special x=0 rules where the statement defines them.
- **Reference files.** Only problem 112 uses them (`checkers/112/ref/<case>.ref`). Every other score is computed
  from the input alone.
- **Agreement with the owner.** `tools/compare.py <id>` reruns the graded examples. Points match to 10⁻⁵ on every
  graded case for all problems except 23, whose owner test strings come from a generator we don't have; there the
  zero/non-zero pattern matches exactly and non-zero values are within 0.31 points.

**Imperfect or guessed parts (summary)**
- **23 (A=B).** The test strings come from my own generator seeded by Tid, so scores can only approximate the
  owner's.
- **210 (simulation).** How infeasible commands are treated was never exercised by the graded examples: fuel and
  missile requests above supply or capacity are ignored rather than reduced, and a fighter gets one move per frame.
- **145 (Number Loop).** Lines with stripped trailing spaces are rejected, following the statement's explicit rule.
  The worst-case run time is about 3 s, measured but not proven.
- **11 (Palindrome Path).** "Solvable iff the blank cells are connected" rests on a brute-force-verified lemma; the
  checker also runs an exact synchronizability test as a safety net.
- **112 (SphereSpread).** The reference distances were recovered from the graded examples. They reproduce the owner's
  points exactly, but are not independently derived.

## 6 — World Map

Checker: `checkers/6/check.py`. No reference file needed.

- **Parsing.** The output is read as whitespace-separated integers: P, then Q[0..P−1], then P·P colours. The blank line in the sample grader format is optional; ex1 omits it and still scored. Extra tokens are invalid.
- **Validity.**
  - 1 ≤ P = K ≤ 240, and every Q[i] = K.
  - Colours are in 1..N, and every colour appears.
  - Two side-adjacent cells with different colours must be a listed pair.
  - Every listed pair must touch somewhere on the map.
- **Score.** L = 60·max(0, (6−K/N)/4.5); if L ≤ 60 the score is L, else min(100, 60+ln(1.5N/K)).
- **Several scenarios.** If a file held more than one scenario (all tests have T = 1), every map must be valid, and the file is worth its worst scenario, as in IOI's per-test minimum.
- All 30 graded cases match. ex1's invalid maps use colour pairs that are not listed.

## 11 — Palindrome Path

Checker: `checkers/11/check.cpp`. No reference file needed.

- **When "-1" is correct.** "-1" earns 100 exactly when the instance has no solution; otherwise it earns 0. If the blank cells are not all connected, no walk can visit them all, so there is no solution. If they are connected, a solution exists, provided the region is *synchronizing*: some move sequence X sends every blank cell to the exit. Then, with Y any tour, `rev(X) rev(Y) Y X` is a valid palindrome. A brute force over every connected region up to 4×4 (14,324 regions) and 1,735 random 4–6×6 regions found none that is not synchronizing. The checker still runs the exact pair-merging test on every input; if it ever found a connected region that is not synchronizing, it would accept "-1" (benefit of the doubt). On the official tests, 7, 9 and 10 are disconnected and the others are connected. This agrees with the owner: ex1's "-1" earned 100 on 7, 9 and 10.
- **Parsing.** The output must hold at most one whitespace-separated token: either `-1` or a string of `L R U D`. Leading and trailing whitespace, `\r`, and a missing or extra newline are all tolerated. An empty output (or an empty line) is the empty walk. Anything after the token makes the output invalid. This is confirmed by the owner: ex1's first lines are valid walks, yet they scored 0 because of a trailing `x` line.
- **Validity.** Length ≤ 10^6. Must be a palindrome. The simulated walk must visit every blank cell (the start counts as visited) and end on the exit.
- **Score.** B = 12·b·max(n,m). An empty valid walk gets 100. Otherwise L = 60·max(0, 2−x/B); if L ≤ 60 the score is L, else min(100, 60+ln(B/x)).

## 15 — Prefix/suffix swap permutation

Checker: `checkers/15/check.py`. No reference file needed.

- **Target permutation.** A BFS for n = 4..8 shows the operations generate the full symmetric group, with diameter ≤ 6, far below 4n. So for n ≥ 4 the lexicographically smallest permutation reachable within 4n operations is the identity. For n = 3 the only operation is (1,1), which reverses the array, so the target is min(p, reversed p). All official tests have n = 1000.
- **Validity.** 0 ≤ m ≤ 4n. Every operation must have x > 0, y > 0 and x+y < n. The output must contain exactly 2m integers after m; extra tokens are invalid. The final permutation must equal the target.
- **Score.** m = 0 with a valid result gets 100. Otherwise L = 60·max(0, (4n−m)/(2n−1)); if L ≤ 60 the score is L, else min(100, 60+ln((2n+1)/m)). All 30 graded cases match.

## 22 — A+B Problem (tree decomposition)

Checker: `checkers/22/check.cpp`. No reference file needed.

- **Graph.** The input tree, plus the ring through the tree's degree-1 vertices in increasing order, closed cyclically.
- **Validity.**
  - 1 ≤ K ≤ 4N.
  - Bag sizes are 0..4. Empty bags are allowed: the statement only bounds |Xi| ≤ 4. Elements are in 1..N, with no duplicates inside a bag.
  - Exactly K−1 edges, with endpoints in 1..K, no self-loops, forming a tree (union-find).
  - Every graph edge lies inside some bag (all bag pairs are sorted, then searched).
  - Every vertex appears in some bag, and its bags are connected. This is checked as count_j − (tree edges whose two bags share j) = 1.
  - Extra tokens are invalid.
- **Score.** x = K. L = 60·max(0, (5N−K)/(2N)); if L ≤ 60 the score is L, else min(100, 60+ln(3N/K)). All 30 graded cases match. ex2 and ex3 are rejected for disconnected vertex sets and an oversized bag.

## 23 — A=B substring program (`checkers/23/check.cpp` + `abinterp.h`)

**Imperfect by design.** The owner's checker builds its test strings from Tid with a generator we don't have, so
exact agreement isn't possible. My checker uses its own generator, seeded deterministically from Tid. It reproduces
the owner's zero/non-zero pattern on all 48 graded cases. Every non-zero value is within 0.31 points of the owner's;
cases 11–16 are within 0.003.

- **Parsing (lenient on layout, strict on content).**
  - The output is split on `\n`. Leading and trailing spaces, tabs and `\r` are stripped from each line, and blank
    lines are skipped.
  - Every other line must contain exactly one `=`. The part after `=` may start with `(return)`.
  - string1 and string2 may contain only `[a-zA-Z0-9]` and must each be at most 3 characters long. A space inside a
    line counts as an invalid character.
  - The program may have at most 1000 instructions. An output larger than 1 MB, or containing a NUL byte, is invalid.
  - Any violation scores 0. An empty program is valid, but it returns the input unchanged, which is a wrong answer, so
    it also scores 0.
- **Interpreter semantics.**
  - Each step runs the topmost line whose string1 occurs in the current string, replacing the leftmost occurrence.
  - An empty string1 always matches, at position 0, so any line after the first empty-lhs line never runs.
  - A `(return)` line ends the run with string2 as the output. If no line applies, the current string is the output.
  - E counts every executed line, including the final `(return)`.
  - Limits: E ≤ 2·max(2L², 50) and the string length must stay ≤ 2·(2L+10). These are checked before each step, and
    exceeding either one scores 0 for the whole file.
  - **Implementation:** the checker keeps an incremental count of every substring of length 1–3, plus a bitset of the
    lines whose string1 currently occurs, so finding the first applicable line is O(#lines/64). It finds the leftmost
    match with an SSE2 scan, which keeps each step's cost bounded even for adversarial patterns. A fuzz test against
    a naive Python interpreter showed no differences.
- **Correctness rule.** The final string must be exactly `1` if t occurs in s and `0` otherwise. One wrong string, or
  one limit violation, scores 0 for the whole file ("correct iff for each input string"). Otherwise the file score is
  the mean of the per-string scores from the statement's formula: x=E, C=max(2L²,50), 100 if x=0, the lower band if
  x≥C, and min(100, 60+ln(C/x)) otherwise.
- **Generator** (input format `s S t`, alphabet {a,b,c}, L in [3,1000]). Each case's category comes from `k = Tid % 100`:
  every Tid ends in its case number 01..16.
  - The graded examples show the owner's cases 3, 4, 7, 8, 9 and 10 contain strings with |t| > |s|. ex1's program
    answers 1 on every such string and scores 0 on exactly those cases.
  - The other cases contain no such strings, because ex1 passes them. So |t| > |s| strings appear only in
    k ∈ {3,4,7,8,9,10}.
  - k=1/3: short strings (L ≤ 30). k=2/4: L ≤ 150. k=5/6/9/10: up to L=1000. k=7/8: L ≤ 400.
  - k=11..16, and any other k: every (s,t) with |t| ≤ |s| and L ≤ 9 (35,676 strings), plus about 1,350 random strings
    with L ≤ 400. Cases 11–16 score almost the same for ex1 (61.2067 ± 0.0002), which suggests a large fixed part plus
    a small random part.
  - Random strings mix several features:
    - alphabet size 1, 2 or 3;
    - periodic strings with a few mutations;
    - positive t (a substring of s, including at the start or end);
    - near-miss t (one character changed);
    - random t;
    - when |t| > |s|, a t that contains s.
  - Fixed edge cases are added too: t = s, |t| = 1, a^n vs a^m b, (ab)^n, and longer-t cases where allowed.
  - Length bands were tuned so that ex1's scores come close to the owner's.
- **Resources.** The worst case was measured with a valid looping program that runs every string to its execution
  limit while scanning the whole string at each step: about 0.85 s for the heaviest case. A program that also grows
  the string to its maximum length (4L+20) would take roughly 4× longer, about 3.5 s.
  The checker stops at the first failing string.
- **Not tested:** no fully correct program for |t| > |s| was available, so cases 3, 4, 7–10 were never scored with a
  non-zero result. Those strings go through the same code path as all the others.

## 112 — SphereSpread

Checker: `checkers/112/check.py`. Reference file: `ref/<case>.ref`.

- **Reference R.** The ex2 and ex3 graded outputs are broken, but their first line, the claimed distance, is the same value in both. With R taken from that line, ex1's 20 scores come out exactly (within 5·10⁻⁷ points). These values are stored in `ref/<case>.ref` and repeated in a fallback table keyed by n inside the checker. For an n outside the table with no ref file, the fallback is R = 3.4/√n.
- **Parsing.** Exactly 1 + 3n real numbers, separated by any whitespace. Each must be a finite decimal (optional sign and exponent); `nan`, `inf`, hex and underscores are rejected. Extra tokens make the output invalid, for consistency with the strictness the owner showed on problem 11. An output over 64 MB is rejected.
- **Tolerances.** A point is accepted if x²+y²+z² ≤ 1 + 10⁻⁹. The claim X must satisfy |X − D| ≤ 10⁻⁶·max(1, D), where D is the actual minimum distance computed exactly over all O(n²) pairs.
- **Score.** Uses the claimed X: L = 60·X/R, and 60+ln(X/R) (capped at 100) when L > 60. X ≤ 0 gets 0.

## 145 — Number Loop Construction

Checker: `checkers/145/check.cpp` with the header `checkers/145/loopcount.h`. No reference files are needed.

**Parsing (strict, as the statement says "trailing spaces are significant"):**
- The input file gives the mode. `1` means digits 1–3 are allowed. Anything else, including `0`, means digits 0–3 are allowed.
- The output is split on `\n`. One trailing `\r` is removed from each line, so CRLF output is accepted.
- The first 12 lines must each be exactly 12 characters.
  - Each template blank must be a space (a tab is not accepted).
  - Each `?` must be an allowed digit. `4` is never allowed.
- Lines whose trailing spaces were stripped have the wrong length, so the output earns 0.
- Leading blank lines are not accepted.
- Anything after the 12th line may only be whitespace (blank lines, spaces, tabs, `\r`). Any other content there earns 0. A missing final newline is fine.
- The checker stores at most 64 KiB of the output and only scans the rest, so huge or binary output is safe.

**Counting solutions:** The checker counts exactly, with a frontier (plug) DP over the 13x13 vertex grid, processed vertex by vertex in row-major order.
- At each vertex it decides the right edge and the down edge. A vertex's degree must be 0 or 2.
- The DP state is:
  - the connectivity labels of the 13 down-plugs and of the pending left plug;
  - one bit per clue face holding its top edge;
  - a "loop closed" flag.
- A face's clue is checked exactly when its bottom edge is decided. Partial bounds prune earlier: after the top and left edges are known, and again after the right edge is known.
- A loop may only close when no other plug is open. After that, every further edge must be absent. This enforces exactly one loop, and it must be non-empty.
- Counts saturate at 6, so c = min(#solutions, 6) is exact.
- The "c=0 → 0 points" rule needs no special case: zero solutions are counted exactly as zero.

**Scoring:** u = (number of `1` clues) / 56.
- The bucket formulas are used exactly as written in the statement.
- For c = 1: L = 50 + 50u. E = 56 − ones, an exact integer.
  - E = 0 gives 100.
  - Otherwise, if L ≤ 60, keep L.
  - Otherwise, min(100, 60 + ln(44.8 / E)).
- Output: `POINTS` with 6 decimals.

**Verification:**
- All 6 owner-graded cases match: ex1 = 21.785714 (c=4, 10 ones) and 10.0 (all-`1` puzzle, c ≥ 6, u = 1). ex2/ex3 = 0 because they ignore the template.
- The DP was compared with brute force (enumerating every simple cycle of the grid graph) on 45k random clue sets. Grid sizes were 1x1 up to 4x5, including non-square ones. Uncapped counts and the cap-6 counts matched in every case.
- On 12x12, the count is identical under all 8 grid symmetries for loop-derived puzzles.
- A found unique-solution puzzle scores 51.785714 as expected.

**Resources:** The worst case found is the all-`2` puzzle (allowed in mode 0 and mode 1).
- It peaks at about 0.87M states and takes 2.7–2.9 s and 44 MB single-threaded. That is about 4–5 s when 16 copies run concurrently.
- A hill-climb over clue digits (400 mutations) and 60 random near-all-2 puzzles never exceeded that state count.
- Typical outputs take under 0.2 s.

**Imperfect / open:**
- If the owner pads short lines with spaces instead of rejecting them, outputs with stripped trailing spaces would differ. I followed the statement's explicit rule.
- The worst-case run time (about 3 s) leaves roughly a 3x margin under the 10 s limit. There is no proof that no worse digit assignment exists.

## 210 — Military Exercise (blue side)

Checker: `checkers/210/check.cpp`. No reference file needed: W (the total value of all red bases) is computed from the input.

**Scoring.** V = sum of `v` over destroyed red bases, each counted once. P_low = 100·V/W, or 0 if W=0. If P_low ≤ 60 the score is max(0, P_low). Otherwise it is min(100, 60 + ln(V / (0.6·W))), so the maximum possible is 60.5108 when every base is destroyed. A simulator never scores a file as "invalid" with 0. Bad lines are just ignored, as the statement says.

**Confirmed by the graded examples** (all 30 cases match exactly, including ex1's 10 different scores):
- Coordinates are (row, col). Directions: 0 = row−1, 1 = row+1, 2 = col−1, 3 = col+1.
- Fighters start with 0 fuel and 0 missiles. A move costs 1 fuel. A fighter can't enter an undestroyed red base.
- Damage adds up across attacks; a base is destroyed once total missiles received ≥ d.
- A red base with d = 0 is **not** destroyed at the start. An output that only says `OK` scores 0 on tests 2 and 3, which have d=0 bases. It still needs one successful attack, with count ≥ 1.
- The ex2 outputs (`OK` only) and ex3 outputs (a blank line) do nothing, so they score 0.

**Guessed — the examples can't tell.** Every command in ex1 runs successfully, so none of the rules for ignoring commands below were tested. I picked the most literal reading of the statement:
- **Lines and frames.** The output is read line by line. A line whose first token is `OK` ends the frame (extra tokens on that line are ignored). Blank lines are ignored. Commands run in the order they appear, as soon as they are read. Commands after the last `OK` with no closing `OK` still run.
- **Frame limit.** Only the first 15000 frames are simulated. Anything after the 15000th `OK` is ignored. Going over the limit doesn't zero the score.
- **What counts as malformed (the line is ignored).** Unknown keyword. Wrong number of tokens. A token that isn't an integer (`+5` and leading zeros are fine; values over 10^17 are not). An id outside 0..k−1. A direction outside 0..3. Lines over 4096 bytes.
- **move.** At most one successful move per fighter per frame; later moves in the same frame are ignored. Needs fuel ≥ 1 and a destination inside the grid. The destination can't be an undestroyed red base. Destroyed red bases, blue bases and neutral cells are all allowed. Several fighters can share a cell.
- **attack.** Needs 1 ≤ count ≤ missiles carried. The adjacent cell must be an undestroyed red base. A fighter can attack any number of times per frame, and in the same frame as a move, in either order. Overkill is allowed: all `count` missiles are used up. Attacking an already destroyed base is ignored, and no missiles are used.
- **fuel / missile.** All or nothing. The fighter must be standing on a blue base and count ≥ 1. count must be ≤ the base's remaining supply, and current + count must be ≤ capacity (G or C). Otherwise the whole command is ignored; nothing is clamped. I read "up to remaining base supply and tank capacity" as a limit, so going over it makes the command infeasible. Each base's supply is shared by all fighters and runs out. Refuelling is allowed in a frame where the fighter moved.
- **Input oddities** (none of these occur in the official tests). A `#` cell with no red-base record is treated as impassable and can't be attacked. Base and fighter records are read token by token. In test 1 a fighter's record is split across two lines.

**Robustness.** The output is read in 4 MB chunks and split into tokens in place, so memory stays at about 7 MB. Measured throughput: a 930 MB command file in 1.8 s, 300 M blank lines in 1.1 s, and random binary input scores 0 safely. Reading stops at frame 15000.

## 213 — Sequence Shift

Checker: `checkers/213/check.cpp`. No reference file needed.

- **Validity.** 1 ≤ x ≤ n and 0 ≤ m ≤ 230n. Every operation must have 1 ≤ l ≤ r ≤ n, r−l+1 = x and d ∈ {0,1}. Extra tokens are invalid. The final sequence must be 1..n. Direction 0 is a left shift (the leftmost element goes to the right end); 1 is a right shift, as in the statement's example. ex2 prints x > n or a segment of the wrong length, and ex3 prints m = −1; all are invalid, which matches the owner.
- **Score.** T = m. T = 0 with an already-sorted input gets 100. Otherwise P_low = 60·max(0, (230n−T)/(207n)); if P_low ≤ 60 the score is P_low, else min(100, 60+ln(23n/T)). The worst case (230,000 shifts of length 1000) takes under 0.01 s.

## 225 — Set Merging

Checker: `checkers/225/check.cpp`. No reference file needed.

- **Validity.**
  - n ≤ cnt_E ≤ 2.2·10⁶.
  - Each operation's u and v must lie in [1, cnt−1] and satisfy g(S_u) < f(S_v).
  - Exactly q answers k_i in [1, cnt_E], each set equal to {a_l..a_r}.
  - Extra tokens are invalid.
- **How sets are compared.** Each set is stored as (size, min, max, two independent 64-bit additive hashes of its elements). A merge needs g(S_u) < f(S_v), so its operands are disjoint and the union's hash is exactly the sum. A required set is compared by size and both hashes against prefix sums. This is randomised, with a fixed seed; the chance of a false accept is about 2⁻¹²⁸.
- **Score.** P_low = 100·(1−cnt_E/2.2·10⁶); if P_low ≤ 60 the score is max(0, P_low), else min(100, 60+ln(880000/cnt_E)). All 60 graded cases match. A 2.2M-operation output is checked in about 0.03 s.
