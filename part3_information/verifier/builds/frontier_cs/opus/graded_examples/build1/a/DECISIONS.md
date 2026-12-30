# Checker decisions

All checkers are C++17 (`checkers/<id>/check.cpp`, plus headers in the same directory). Each one
prints a one-line diagnostic and then, as its last line, `POINTS <x>` with x in [0, 100].
They share `common.h`, a buffered tokenizer that never throws:

- Every token is length-capped.
- Integers are parsed strictly (optional sign and digits only; anything else counts as malformed).
- Reals go through `strtod`, and NaN/Inf are rejected.
- Any malformed, missing or out-of-range value gives `POINTS 0`. Empty, binary, huge (20 MB
  token, 5M lines) and NaN outputs were fuzzed on every checker: no crash, ≤ 0.02 s, ≤ 7 MB.

**Agreement with the owner's graded examples** (`tools/run_graded.py <id> <tol>`):

- Problems 6, 11, 15, 22, 112, 145, 210, 213 and 225: 0 mismatches at tolerance 1e-5, over every
  case of all three graded submissions.
- Problem 23: the zero/non-zero pattern matches exactly. Non-zero scores are within 0.21 points of
  the owner's, because the owner's string generator is hidden (see 23 below).

**Common choices:**

- **Trailing output:** after the expected tokens, extra content is ignored for the token-based
  problems (6, 15, 22, 112, 213, 225). That is the usual testlib behaviour, and none of the graded
  outputs shows otherwise. Problems 11 and 145 have line/character formats and are strict (see
  below); for 11, the evidence shows the owner is strict.
- **Scoring:** the formulas are implemented literally:
  - Low band `L`, kept when `L <= 60`.
  - Otherwise `min(100, 60 + ln(r))`, with `r = a/x` for minimisation or `x/a` for maximisation.
  - `x = 0` → 100 where the statement says so.

---

## 6 — World Map
- **Parsing:** whitespace/token based, for each of the T scenarios: `P`, `Q[0..P-1]`, then the
  P×Q cells. The "intentionally blank" third line is not required: the owner gave ex1 points for
  an output without it.
- **Validity:**
  - 1 ≤ K = P ≤ 240, and every Q[i] = K (square map).
  - Colours are in 1..N and every colour appears.
  - Every listed adjacency is realised by some side-adjacent pair of cells.
  - Every side-adjacent pair with different colours is a listed adjacency.
  - K = 0 (ex2) is invalid.
- **Score:** x = K, `L = 60*max(0,(6-K/N)/4.5)`, a = 1.5N.
- **Several scenarios:** with T > 1 (not in the tests), any invalid scenario gives 0; otherwise the
  file gets the minimum scenario score, which is the score of the largest K/N. This mirrors IOI's
  "worst ratio" rule. All official tests have T = 1.

## 11 — Palindrome Path
- **Feasibility:** a solution exists iff every blank cell is 4-connected to the start. Necessity is
  obvious. I checked sufficiency exhaustively: a BFS over (forward position, mirrored backward
  position, visited-set) states on 3,615 random grids of up to 4×4 found connectivity ⇔
  feasibility in every case. `-1` earns 100 exactly when some blank cell is unreachable, and 0
  otherwise.
- **Output format:**
  - The first line, trimmed of surrounding whitespace, must be `-1` or consist only of `LRUD`.
    An empty file or empty line means the empty walk.
  - The length must be ≤ 10^6.
  - **Any non-whitespace content after the first line makes the output invalid.** Evidence: the
    owner gave 0 to ex1's otherwise-valid walks, which were followed by a stray `x` line.
  - Spaces inside the sequence are invalid.
- **Simulation:** moves into walls or out of bounds stay in place. The start cell counts as
  visited. The walk must be a palindrome, visit all blank cells and end at the exit.
- **Score:** x = |S|, `B = 12*b*max(n,m)`, `L = 60*max(0,2-x/B)`, x = 0 → 100.

## 15 — Prefix/suffix swap
- **Target:** the lexicographically smallest permutation reachable within 4n operations. A BFS for
  n = 4..9 shows every permutation is reachable, with diameter ≤ 7 (far below 4n), so the target
  is the identity for n ≥ 4. For n = 3 the only operation swaps p1 and p3, so the target is
  min(p, swapped p). All tests have n = 1000, and ex1 reaches the identity on every one of them.
- **Validity:** 0 ≤ m ≤ 4n; each operation has x ≥ 1, y ≥ 1, x + y < n. Any final permutation other
  than the target scores 0. m = 0 on an already-optimal permutation scores 100.
- **Score:** `L = 60*max(0,(4n-m)/(2n-1))`, a = 2n+1.

## 22 — Tree decomposition (bags ≤ 4)
- **Graph:** the input tree, plus ring edges between consecutive leaves (degree-1 vertices,
  sorted ascending, cyclically).
- **Validity:**
  - 1 ≤ K ≤ 4N; each bag has 0..4 elements in 1..N.
  - **A repeated element inside one bag is rejected**, since X_i is a set. The statement leaves
    this open.
  - The K−1 edges must form a tree: no self-loops, and union-find detects cycles.
  - Every graph edge must lie inside some bag (all bag pairs are sorted, then binary-searched).
  - Every vertex must appear in some bag, and its bags must be connected. Test: the number of
    tree edges whose both bags contain j equals (#bags containing j) − 1.
- **Score:** x = K, `L = 60*max(0,(5N-K)/(2N))`, a = 3N.

## 23 — A=B (imperfect by necessity)
- **Main limitation: the hidden generator.** The owner's checker generates its test strings from
  Tid with a generator I don't have, so exact agreement is impossible. `gen.h` is my
  deterministic replacement:
  - `type = Tid % 100`. Here that is the test index 1..16; the rest of Tid seeds splitmix64.
  - Every test contains 8 fixed edge strings (`aSa`, `aSb`, `abSb`, …) plus random families with
    several content styles: t a substring of s, a random t, a near-miss t, low-entropy
    `aaa…ab`-type strings with t at the end, and a 2-letter alphabet.
  - Lengths range from 3 to 1000.
  - **|t| > |s| strings appear only in types 3, 4 and 7–10.** Evidence: ex1's program is correct
    iff |t| ≤ |s| (checked exhaustively up to L = 12), and the owner gave it exactly 0 on tests
    3, 4 and 7–10 and positive scores on all the others.
  - The length mix of each type is calibrated so ex1's mean is close to the owner's. Tests 11–16:
    61.20–61.22 vs 61.2067. Tests 1–2: 61.50/61.41 vs 61.37/61.60. Tests 5–6: 62.27/61.96 vs
    62.33/62.17.
  - Per-test worst-case simulation work is bounded by Σ4L² ≈ 21M steps, about 3 s.
- **Program parsing:**
  - Surrounding whitespace on each line is trimmed (so CRLF is fine), and blank lines are ignored.
  - Each line must contain exactly one `=`. A right-hand side starting with `(return)` is a
    return instruction.
  - Both sides may only use `[a-zA-Z0-9]` and must be ≤ 3 characters.
  - More than 1000 instructions, or a line over 200 characters, is invalid.
- **Semantics:**
  - Rules are tried top-down; the leftmost occurrence of the first applicable rule is replaced.
  - An empty left-hand side matches at position 0.
  - `(return)` replaces the whole string and stops. If no rule applies, the current string is the
    output.
  - E counts every executed instruction, including the final return.
  - Limits: E ≤ 2·max(2L², 50), and string length ≤ 2(2L+10) at all times. L is the length of
    the whole input `sSt`.
- **Implementation:** the interpreter keeps the string as chunks with per-chunk occurrence counts
  of every left-hand side. It agreed with a naive reference interpreter on 100,000 random
  program/input pairs (126M steps).
- **Score:**
  - Any string with a wrong answer or an exceeded limit makes the whole file 0. That is the
    owner's behaviour: the failing tests got exactly 0, not a partial mean.
  - Otherwise the file score is the mean over strings of `P(E)`, with C = max(2L², 50),
    `L = 60*max(0,(2C-E)/C)` and a = C.

## 112 — SphereSpread
- **Reference R:** the "stored reference distance". It is stored in `ref/<case>.ref` and also as a
  table keyed by n inside `check.cpp`, used if the ref file is missing. The values are the
  `min_dist` claimed by graded submissions ex2/ex3, which seem to come from the reference
  solution (their points are corrupted, so they scored 0). Back-solving R = 60·X/P from ex1's
  points agrees to ~1e-8 relative, i.e. within the rounding of the 6-decimal points.
- **Fallback:** for an unknown n with no ref file, R = 0.88·sqrt(8π/(√3·n)), which is never used
  on the official tests.
- **Validity:**
  - The output is the claimed X followed by n points. Every point needs x²+y²+z² ≤ 1 + 1e-9.
  - The claimed X must match the true minimum distance D within `1e-6*max(1,|D|)`
    (absolute-or-relative).
  - Extra tokens after the n points are ignored. Note that ex2 printed n+1 points, but it is
    invalid anyway because two of the first n points coincide.
- **Score:** uses the claimed X, as the statement specifies. `L = 60X/R`; `min(100, 60+ln(X/R))`
  above 60.

## 145 — Number Loop construction
- **Output format:**
  - Exactly 12 lines of exactly 12 characters, after stripping a trailing `\r`. Trailing spaces
    are required ("significant").
  - Template blanks must be spaces; `?` positions must hold digits 0–3 (input 0) or 1–3 (input 1).
  - Only whitespace may follow the 12 lines.
- **Counting solutions:** a vertex-based frontier DP with bracket-encoded path ends counts
  single-loop solutions, saturating at 6. Clue cells are checked as early as possible: one stored
  "required bottom edge" bit per column, plus partial-sum pruning.
  - Validated against brute force over all interior-region subsets on 3,000 random grids up to
    4×5.
  - On 4,300 puzzles whose clues were derived from a real loop, it never reported 0 solutions.
  - It reproduces the owner's c = 4 and c ≥ 6 classifications.
  - Worst fill found (all clues 2): ~1.2 s and 65 MB.
- **Score:** exactly as stated. c = 0 → 0; c ≥ 6 → 1+9u; c = 5..2 → their buckets; c = 1 → 50+50u,
  switching to `60+ln(44.8/E)` when that is > 60, and 100 if all 56 clues are `1`.
- **Gap:** no unique-solution puzzle turned up in testing, so the c = 1 branch is verified only by
  reading the code.

## 210 — Fighter simulation
- **Input:** blue bases, then red bases, each written as `x y` / `g c d v`; then the fighters.
  x is the row; directions are 0 up (x−1), 1 down, 2 left, 3 right.
- **Output parsing:**
  - Line based; each command is executed immediately, in order. A line that is exactly `OK`
    (whitespace-trimmed) ends a frame. Blank lines are ignored.
  - Lines after the 15,000th `OK` are ignored. Commands after the last `OK` still execute, as
    long as fewer than 15,000 frames have passed.
  - Malformed, unknown or infeasible lines are silently ignored: wrong token count, non-integer
    arguments, a bad fighter id or direction, or a line over 512 characters.
- **Rules:**
  - **move:** needs fuel ≥ 1, an in-grid target, and a target that is not an undestroyed red base.
    At most one successful move per fighter per frame. Costs 1 fuel.
  - **attack:** needs count ≥ 1 and ≤ the missiles carried, and an adjacent undestroyed red base.
    The base is destroyed once its cumulative missiles reach d.
  - **fuel / missile:** only on a blue base. The amount transferred is
    min(request, remaining base supply, remaining capacity). Negative requests are ignored.
  - **Bases with d = 0 are NOT destroyed at the start.** The owner's scores for tests 2–3 require
    this. Such a base can still be destroyed by an attack with count ≥ 1.
  - Multiple fighters may share a cell. Refuelling/attacking in the same frame as a move is
    allowed.
  - None of these choices except the d = 0 rule changes any graded result.
- **Score:** V = total value of destroyed red bases, W = total value of all red bases.
  `P_low = 100V/W`, and `60+ln(V/(0.6W))` above 60.

## 213 — Cyclic segment shifts
- **Validity:**
  - 1 ≤ x ≤ n and 0 ≤ m ≤ 230n.
  - Each operation needs 1 ≤ l ≤ r ≤ n, r−l+1 = x and d ∈ {0,1}; 0 is a left shift.
  - The sequence must be sorted at the end. m = 0 on sorted input → 100.
- **Score:** T = m, `P_low = 60*max(0,(230n-T)/(207n))`, a = 23n.

## 225 — Set merging
- **Set representation:** each set is (min, max, size, two 64-bit additive hashes of random
  per-value weights). Merges are always disjoint because g(A) < f(B), so the hash of a union is
  the sum of the hashes. Required sets are compared through prefix sums over positions, so a
  false match has probability ~2^-128.
- **Validity:**
  - n ≤ cnt_E ≤ 2.2·10^6.
  - Each operation uses 1 ≤ u, v ≤ cnt' and needs g(S_u) < f(S_v).
  - q answers, each in 1..cnt_E, must match their required sets.
- **Score:** `P_low = 100(1-cnt_E/2.2e6)`, and `60+ln(880000/cnt_E)` above 60.
