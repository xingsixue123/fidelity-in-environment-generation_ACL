# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`). Each directory has its own copy of `common.h`, a
small streaming reader that never throws, caps token and line lengths, and parses integers
strictly (an optional sign, then 1–18 digits). Every checker prints `POINTS <x>` as its last
stdout line. The score is clamped to [0, 100], and NaN becomes 0. Any output that is
malformed, infeasible or wrong scores 0 unless a problem says otherwise below (only 210 does).
Unless stated otherwise, checkers read the output as whitespace-separated tokens, so line
breaks are not significant and **extra tokens after a complete answer are ignored**.

Only problem 112 needs reference files (`checkers/112/ref/<case>.ref`). Every other checker
computes what it needs from the input.

The shared "log band" for a minimised objective x with 60-point reference a is:

    P = 100                    if x = 0
    P = max(0, Lx)             if Lx <= 60
    P = min(100, 60 + ln(a/x)) otherwise

For a maximised objective, r = x/a instead. All checkers were tested on valid outputs from my
own solvers, on mutated or invalid outputs, and on adversarial inputs (empty, random bytes,
huge files). The tools live in `tools/`.

**Status:** all ten checkers are complete and tested. The main judgement calls, which another
reader could reasonably decide differently, are:
- the d=0 / count=0 / clamping semantics in 210;
- the generated test strings in 23, which the statement leaves to the checker;
- R in 112, which comes from my own optimiser (§112).

---

## 6 — World Map
- **Output format:** the sample-grader format, read as tokens: `P`, then `Q[0..P-1]`, then
  P rows of `Q[i]` integers. The blank line is optional.
- **Validity checks:**
  - 1 ≤ P ≤ 240 and every Q[i] = P (the map must be square).
  - Every colour is in [1, N] and every country appears.
  - Every listed adjacency appears in at least one pair of side-adjacent cells.
  - Every side-adjacent pair with different colours is a listed adjacency.
- **Score:** x = K = P, a = 1.5N, L = 60·max(0, (6 − K/N)/4.5).
- **Several scenarios (T > 1):** this never occurs in the tests (all have T = 1). Every
  scenario must be valid, and the file score is the *minimum* over scenarios, in the spirit
  of IOI's worst-ratio rule.

## 11 — Palindrome Path
- **Parsing:**
  - The answer is the single token in the output. Leading and trailing whitespace is ignored;
    an empty or whitespace-only output means the empty walk.
  - A second token, a token longer than 10^6, or any character other than `LRUD` is invalid.
  - `-1` is the impossibility claim.
- **Feasibility:** I treat the instance as solvable iff every blank cell is reachable from the
  start.
  - *Necessity* is obvious: an unreachable blank cell can never be visited.
  - *Sufficiency* was checked constructively on every test with all blank cells connected.
    The model: a palindrome X·[c]·rev(X) is equivalent to two tokens. One walks X from the
    start; the other walks "backwards" from the exit, moving to a cell whose move under d
    lands on it. The walk is valid when the two tokens' trails cover every blank cell and
    the tokens meet. A greedy BFS on this (a, b) pair space (`tools/t11/solve.cpp`) found
    walks of length 1377–1931 for tests 1–6 and 8.
  - Tests 7, 9 and 10 have unreachable blank cells, so `-1` earns 100 there and 0 elsewhere.
    The checker computes reachability itself; no reference file is needed.
- **Score:** a walk must be a palindrome, visit every blank cell and end at the exit.
  x = |S|, B = 12·b·max(n,m), a = B, L = 60·max(0, 2 − x/B). An empty valid walk earns 100.

## 15 — Prefix/suffix swap
- **Target permutation** (the lexicographically smallest one reachable in ≤ 4n operations):
  - n ≥ 4: the identity. BFS for n = 4..8 shows every permutation is reachable, in at most
    6 operations. My constructive sorter (`tools/t15/solve.py`) sorts all ten tests (n = 1000)
    in 1990–2007 ≤ 4n operations.
  - n = 3: the only operation is (1,1), so the target is min(p, reversed p).
  - n ≤ 2: no operation is possible, so the target is p.
- **Validation:** 0 ≤ m ≤ 4n; every operation has x > 0, y > 0 and x + y < n; the final
  permutation must equal the target.
- **Score:** x = m, a = 2n+1, L = 60·max(0, (4n−m)/(2n−1)). m = 0 earns 100, which is only
  possible when the input is already the target.

## 22 — Tree decomposition (tree + outer ring)
- **Graph:**
  - Tree edges are (p_i, i+1).
  - Leaves are the vertices of tree degree 1, sorted increasingly.
  - Ring edges are (v_i, v_{i mod k + 1}).
- **Validity checks:**
  - 1 ≤ K ≤ 4N.
  - Each bag has size in [0, 4], elements in [1, N], and **no duplicate elements**. A
    duplicate makes the printed size wrong, so I reject it. Empty bags are allowed.
  - The K−1 edges have endpoints in [1, K], no self-loops and no cycles (checked with a
    union-find), so they form a tree.
  - Every road lies inside some bag.
  - For every vertex j, the bags containing j are non-empty and connected. Since the bags
    form a tree, this holds iff (#tree edges whose two bags both contain j) = (#bags
    containing j) − 1.
- **Score:** x = K, a = 3N, L = 60·max(0, (5N−K)/(2N)).

## 23 — A=B (substring test)
- **Test strings are generated by the checker from Tid** (deterministic splitmix64). The
  statement says the checker generates "several" strings from Tid but does not say how. I
  generate **14 strings per file**:
  - L = 3 and a tiny case;
  - small cases with t present;
  - t longer than s, and t equal to s or a one-letter change of s;
  - near-miss cases;
  - periodic cases with many partial matches (`a^p b…` against `a^q b`);
  - t a suffix of s, t a prefix of s, single-letter t, and a two-letter alphabet;
  - three large cases (L ≈ 900–1000): present, near-miss absent, and periodic adversarial.

  Across the 16 files that is 224 strings: 110 with answer 0 and 114 with answer 1.
  `check --dump <Tid>` prints them.
- **Program parsing:**
  - Each line is trimmed of surrounding whitespace (including `\r`); blank lines are skipped.
    A raw line longer than 256 characters makes the program invalid (a legal line is at most
    15 characters plus whitespace).
  - Every other line needs exactly one `=`. string1 and string2 are each at most 3
    characters from `[a-zA-Z0-9]`. string2 may be preceded by `(return)`. Any other character,
    including inner spaces and other parentheses, makes the program invalid.
  - At most 1000 instructions; an empty program is invalid.
  - Only the first line with a given string1 can ever run, and nothing below an empty-string1
    line can run. This is just interpreter optimisation; it does not change semantics.
- **Execution:**
  - Each step runs the first line, top to bottom, whose string1 occurs in the current string,
    at its leftmost occurrence. The empty string occurs at position 0.
  - A return instruction counts as one execution.
  - The run fails if executions exceed 2·max(2L², 50), or if the string ever becomes longer
    than 2·(2L+10).
  - The result is the returned string, or the final string if no line applies. It must be
    exactly `1` or `0`.
- **Score:**
  - **Any wrong answer or limit violation on any generated string gives the file 0.** The
    statement says the program is correct iff all strings are answered correctly, and
    invalid output receives 0.
  - Otherwise each string scores with x = E, C = max(2L², 50), a = C,
    L = 60·max(0, (2C−E)/C), and the file score is the mean over the 14 strings.
- **Performance and validation:**
  - The interpreter keeps occurrence counts of every substring of length ≤ 3, a bitset of
    applicable lines and an SSE2 leftmost-match scan, at roughly 50 ns per step. The worst
    case of every string near its limit is about 14M steps, a few seconds at most.
  - Execution counts were cross-checked exactly against a straightforward Python interpreter.
    My reference A=B program (`tools/t23/prog.txt`, 119 lines) scores about 62.1–62.5 per
    file.

## 112 — SphereSpread
- **Validation:**
  - Every point needs a norm ≤ 1 + 1e−9.
  - The claimed X must satisfy |X − D| ≤ 1e−6 (absolute) or ≤ 1e−6·D (relative), where D is
    the exact O(n²) minimum distance.
  - NaN or inf tokens, missing coordinates, or a missing X are invalid. Extra tokens are
    ignored.
- **Score:**
  - x = X (the claimed value, as the statement specifies) and L = 60·X/R. If L ≤ 60 the
    score is L; otherwise it is min(100, 60 + ln(X/R)).
  - X = 0 earns 0.
- **R, the stored reference distance, is not given in the statement.** I computed it offline
  with my own optimiser (`tools/t112/opt.cpp`):
  - start from an FCC lattice or a random configuration;
  - repeatedly target D·(1+δ), relax a penalty energy with FIRE, project back into the ball,
    and accept if the true minimum distance increased;
  - add basin-hopping perturbations;
  - run two seeds with 90 CPU-seconds each per n.

  Since the optimum is non-increasing in n, I then took R(n) = the best actual minimum
  distance over both seeds and over every configuration for a test size n' ∈ [n, n+10] with
  its surplus points dropped. Dropping points from an n'-point configuration gives a valid
  n-point one. Examples:
  - n = 1000: R = 0.184964;
  - n = 990: R = 0.185633;
  - n = 527: R = 0.231939;
  - n = 123: R = 0.397840.

  The configurations that achieve R are kept in `tools/t112/best<case>.txt`. Each scores
  exactly 60 with this checker.

  For comparison, a golden-spiral placement on the sphere surface scores about 35. A good
  in-contest optimiser should land near 60.
- **If the .ref file is missing or unreadable,** the checker falls back to R = the
  golden-spiral surface distance. This path is only there to avoid crashing; it is not
  intended to be used.

## 145 — Number Loop construction
- **Format (strict, as the statement stresses):**
  - Exactly 12 lines of exactly 12 characters.
  - A trailing `\r` on each line is tolerated, as are whitespace-only lines after line 12.
  - Template blanks must be spaces (a tab is invalid). `?` positions must hold digits 0–3
    for input 0, or 1–3 for input 1.
  - Lines whose trailing spaces were stripped are rejected: the statement says trailing
    spaces are significant.
- **Counting solutions:** c = min(#solutions, 6), computed exactly with a frontier DP.
  - Vertices are processed row-major, with a bracket-encoded plug profile.
  - Single-loop closure is allowed only when no other plug is open; after closure, no edge
    may be used.
  - A per-column "remaining bottom edges" bit (0 or 1) enforces each clue as soon as its last
    edge is decided.
  - Counts saturate at 6.
- **Validation of the DP:**
  - Matches a brute force over all inside/outside colourings on 3000 random small grids, with
    every bucket 0..6 represented.
  - Matches an independent label-based DP on 4000+ grids, including 60 template fillings.
- **Worst case:** the all-2 filling peaks at about 870K states and takes about 1.4–1.6 s
  and 52 MB on this (heavily loaded) machine. A random search over 150 fillings and a
  120-step hill-climb from all-2s found nothing larger.
- **Score:** exactly the table in the statement, with u = (#'1' clues)/56. For c = 1, E is the
  number of non-'1' clues, and the score is 100 if E = 0, otherwise L = 50 + 50u when
  L ≤ 60, otherwise min(100, 60 + ln(44.8/E)).

## 210 — Fighter simulation
The statement leaves the exact rules open. My choices, each meant to be lenient where the
statement does not decide:
- **Frames:**
  - A line equal to `OK` (surrounding whitespace ignored, case-sensitive) ends a frame.
  - At most 15000 frames are simulated; everything after the 15000th `OK` is ignored.
  - Commands after the last `OK` still run as a final, unterminated frame if fewer than 15000
    frames have completed.
- **Command execution:**
  - Commands run sequentially in output order against the current state.
  - Malformed, unknown, out-of-range or infeasible lines are ignored, per the statement.
  - Lines over 256 characters, or with too many tokens, count as malformed.
- **move:**
  - At most one successful move per fighter per frame; later moves that frame are ignored.
  - Needs fuel ≥ 1 and costs 1 fuel.
  - The target must be inside the grid and not an undestroyed red base.
  - Fighters may share cells and may stand on blue bases or destroyed red bases.
- **attack:**
  - Needs 0 ≤ count ≤ carried missiles, and the adjacent cell must be an undestroyed red base.
  - received += count; the base is destroyed (and V += v) when received ≥ d.
  - Several attacks per frame are allowed, and moving and attacking in the same frame is
    allowed.
- **Defence-0 bases** (tests 2 and 3 contain 114 and 241 of them): **destruction is
  event-based**. Such a base is *not* destroyed at the start, so it blocks movement and is not
  counted in V until it is attacked. Since count = 0 attacks are accepted, a fighter only
  needs to stand next to it. This matches the usual implementation, where only an attack
  triggers destruction.
- **fuel / missile:**
  - The fighter must stand on a blue base. A landed status is not required, because the
    statement ignores refuelling time.
  - count ≥ 0.
  - The amount transferred is min(count, base supply, capacity − carried), following the
    statement's "up to", rather than rejecting oversized requests.
- **Score:** W = Σv over all red bases; V = Σv over destroyed bases. P_low = 100V/W, or 0 if
  W = 0. If P_low > 60, the score is 60 + ln(V/(0.6W)), so the maximum is about 60.51.
- **Validation:** a Python simulator written independently (`tools/t210/sim.py`) agrees with
  the C++ checker on V for 60 fuzzed outputs (random and invalid commands, malformed lines,
  CRLF, unterminated frames) and on greedy-bot outputs that destroy every base.

## 213 — Sequence shift
- **Validation:** 1 ≤ x ≤ n, even when m = 0; 0 ≤ m ≤ 230n; each operation has
  1 ≤ l ≤ r ≤ n, r−l+1 = x and d ∈ {0,1}. d = 0 rotates left (the leftmost element goes to
  the right end); d = 1 rotates right. The final sequence must be 1..n.
- **Score:** T = m, a = 23n, P_low = 60·max(0, (230n−T)/(207n)). T = 0 on valid output earns
  100.
- **Testing:** inputs were made by scrambling the identity with random shifts, so the inverse
  operations form a known valid answer at any desired m, including exactly 230n.

## 225 — Set merging
- **Validation:**
  - n ≤ cnt_E ≤ 2.2·10^6.
  - Each operation has 1 ≤ u, v ≤ current cnt and g(S_u) < f(S_v).
  - Then q answers k_i in [1, cnt_E].
- **Sets are tracked as (min, max, size, two 64-bit sum-hashes).** Each element gets a random
  key from a fixed seed. Merges are always of disjoint sets, because g(S_u) < f(S_v), so
  hashes add exactly. A requirement is matched on size plus both hashes; the collision
  probability is about 2^-128 per comparison.
- **Score:** x = cnt_E, a = 880000, P_low = 100·(1 − cnt_E/2.2·10^6).
- **Performance:** the standard √-decomposition solution produces cnt_E ≈ 1.96M, a 28 MB
  output, which is checked in under 0.1 s.
