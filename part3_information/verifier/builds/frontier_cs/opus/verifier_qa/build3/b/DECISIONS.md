# Checker decisions

Every problem has `checkers/<id>/check.cpp` (C++17) plus `checkers/<id>/common.h`, an identical copy of
the shared header `tools/common.h`. Problems 111, 183 and 247 also have `checkers/<id>/ref/<case>.ref`.
The owner's answers (numbered Q1–Q20 below) are followed exactly. This file records the choices those
answers and the statements left open.

All ten checkers are complete. None is knowingly imperfect on the official tests. The known
limitations, which only matter outside those tests, are listed at the end.

## Rules shared by all checkers

**Reading the output (Q11, Q12, Q17).**
- The output is read as a stream of whitespace-separated tokens. Whitespace means space, `\t`, `\n`,
  `\r`, `\v` and `\f`. Every other byte, including NUL, belongs to a token.
- Line layout is never enforced.
- Integer tokens must match `-?(0|[1-9][0-9]*)`, must not be `-0`, and must fit in int64. Anything
  else is a format error and scores 0.
- Real tokens (problems 42 and 48 only) must match `[+-]?(digits[.digits?] | .digits)([eE][+-]?digits)?`.
  They are converted with `strtod` and rejected if the result is not finite. Hex floats, `inf` and
  `nan` are rejected. A value that underflows to 0 is accepted.
- After the last required token, only whitespace may remain. Anything else scores 0.

**Size limits (Q18, owner left this open).** There is no cap on the size of the output file.
- The reader streams the file with `fread` and stops at the first error.
- Trailing whitespace is scanned quickly: 100 MB of whitespace takes about 0.04 s.
- Two per-token caps exist only to bound memory:
  - Integer tokens longer than 32 characters are rejected. No such token can be in range for any
    field, because leading zeros are not allowed.
  - Real tokens longer than 1 MiB are rejected. That is the only case where a theoretically valid
    output could lose points, and it would take more than a million leading zeros.

**Order of checks.** Format, range and feasibility errors all score 0, so their order does not matter.
When the score is already 0 whatever the rest of the output says, the checker stops early:
- 247: `M >= 2*m_std`;
- 247: `Yes` on an impossible instance;
- 42: `L > 1e18` — see problem 42.

**Score output (Q16).**
- The last line is `POINTS p`. `p = round(P*1e10)/1e10` is printed with exactly 10 decimals, so p is
  P/100 rounded to 12 decimals, times 100.
- The two lines before it are a diagnostic message and `RATIO r`, with r = p/100 to 12 decimals.
- Points are clamped to [0,100], and NaN becomes 0.

**Combining the bands.** Every problem uses the same rule: if `low <= 60` then `P = max(0, low)`,
otherwise `P = min(100, 60 + ln(r))`. In every problem, `low > 60` exactly when `r > 1`, so the two
branches agree at r = 1. Zero-objective exceptions are applied as each statement says.

**Reference values and test order.**
- "Test order" means numeric case order: 1, 2, …, 10 (…, 20), not lexicographic order. This is
  confirmed by problem 183: in numeric order, the pairs of tests with identical N (1–2, 3–4, 9–10)
  get identical R.
- Values that are constant or computable from the input are hard-coded or computed in the checker:
  27, 42, 48, 83, 205, 207, 229. Their reference file is ignored.
- Per-test values (111, 183, 247) are in `ref/<case>.ref`. Each file holds a key identifying the input
  (`n` for 111; for 183 and 247, a 64-bit FNV-1a hash of the input's token stream) and the value.
- The checker uses the ref file only if its key matches the input. Otherwise it uses the same table
  embedded in `check.cpp`, keyed the same way. A missing, empty or swapped ref file therefore still
  gives the right reference.
- `tools/gen_refs.py` regenerates both the ref files and the embedded tables.

**Ref-file confidentiality (Q19, owner left this open).** The ref files and tables contain only
reference numbers, never solutions. The only extra information is 247's feasibility flag, which
anyone can compute from `sum(A) == sum(B)`. Reading them would give a contestant nothing useful. The
ref files can be deleted without changing any score, because the checkers fall back to their
embedded tables.

**Robustness.**
- Each `main` catches every exception (including `bad_alloc`) and prints `POINTS 0`.
- Recursion only happens in 205's treap, where depth is O(log n).
- Every allocation is bounded by the input size, or by quantities that have already been
  range-checked.
- An unreadable or malformed input file (which should never happen) gives `POINTS 0` with a message.

## 27 — rectangle-free point set
- U = floor(min(n·√m + m, m·√n + n, n·m)) is computed exactly in integers as
  `min(isqrt(n²m) + m, isqrt(m²n) + n, nm)`. a = 0.9U.
- Points: `L = 100·min(1, max(0, k/(1.5U)))`. If L ≤ 60 then P = L, otherwise
  `P = min(100, 60 + ln(k/a))`. When k ≥ 1.5U, L itself caps at 100, but the logarithmic branch
  still decides the score.
- k must be in [0, n·m]. k = 0 is valid and scores 0, since a zero objective is not an exception.
- Points must be in range and distinct.
- Rectangle test: the grid is oriented so the shorter side is the set of "columns". Each pair of
  columns may appear together in at most one row. A bitmap of column pairs stops at the first
  repeat, so the test makes at most C(min(n,m), 2) + 1 pair checks.

## 42 — unit squares in a square
- **What is scored.** The objective x is the printed L, and containment is checked against that L.
- **s(n)** uses the owner's table (Q1). For n > 100, n ← ceil(n/4) repeatedly while doubling, until
  n ≤ 100.
  - All 20 tests are non-square, and every chain ends in a table entry.
  - For an n not covered (for example the sample's n = 11, which is not a test), the checker prints a
    warning and uses ceil(√n).
- **Square n** follows the exact-target rule: 100 if L ≤ √n + 1e-12, else 0. It is implemented but
  not used by the tests.
- **Points:** `low = 60·s/L`. If low ≤ 60 the score is low, otherwise `min(100, 60 + ln(s/L))`.
  x = 0 would give 100, but containment makes L = 0 impossible.
- **Angles** are degrees and must satisfy `0 ≤ a < 180`, checked exactly on the parsed double with
  no tolerance. `-0.0` is accepted; `-1e-12` and `180` are rejected. The statement says inputs are
  read as doubles, so a token such as `179.99999999999999999`, which parses to exactly 180.0, is
  rejected too.
- **Containment (Q13):** with h = 0.5(|cos a| + |sin a|), the checker requires `x−h ≥ −1e-7`,
  `x+h ≤ L+1e-7`, and the same for y.
- **Overlap (Q13):** the separating-axis test on the four edge normals. On each axis the overlap is
  `min(hiA, hiB) − max(loA, loB)`, computed from the centre difference so that large coordinates do
  not lose precision. A pair passes if some axis has overlap ≤ 1e-7.
  - Pairs whose centres are more than √2 apart have disjoint circumcircles, so some edge normal
    separates them and they always pass. Only centres in neighbouring cells of a 1.5-wide grid are
    compared.
  - Each square is checked against squares already accepted, so packing density bounds the work, and
    the scan stops at the first overlap. All 75,592 squares stacked on one point fail at once.
  - Grid cells are found by binary search in an array sorted by (cell x, cell y, index), not in a
    hash map. The independent review found an earlier hash-map version that a crafted, valid output
    could slow to 10.9 s: one column of cells whose keys collide. That output now takes 0.02 s, and
    `t42.py` keeps a timing check for this pattern.
- **Huge L:** if `L > 1e18` (after containment), the checker returns 0 without the overlap check. The
  true score would be below 2.4e-14 points, which is 0 at the reported precision. This keeps the grid
  coordinates inside int64.
- **Observation:** with the owner's s(n), the plain integer grid scores slightly above 60 on the large
  tests (up to 60.10) and below 60 on the small ones. That follows from the given values.

## 48 — spheres in the unit cube
- **B and R** are computed in the checker:
  - B = 1/(2k), where k is the smallest integer with k³ ≥ n (exact integer cube root).
  - R = (4√2·n)^(−1/3).
  - Both are rounded to 12 decimals through `printf("%.12f")` (Q2, Q3). This reproduces every example
    the owner gave.
- **Input checks:**
  - Exactly 3n real tokens.
  - Each coordinate must lie in [−1e-12, 1 + 1e-12].
- **ρ** = min(½·min pairwise distance, min over coordinates of min(c, 1−c)), in double precision with
  an O(n²) pair loop (8.4M pairs at n = 4096, which is fast).
  - A coordinate allowed in by the 1e-12 tolerance can make ρ slightly negative. That scores 0, as
    any ρ ≤ B does.
  - Coincident centres give ρ = 0: the output is valid and scores 0.
- **Points:** `low = 60·max(0, (ρ−B)/(R−B))`. If low ≤ 60 the score is low, otherwise
  `min(100, 60 + ln(ρ/R))`. The R ≤ B + 1e-15 rule is implemented but never fires, because R > B on
  every n.
- **R above what is achievable (owner's choice, Q3, applied as given):** for small n the R formula
  exceeds the best possible radius. For n = 2 the optimal radius is about 0.317 (two spheres on the
  diagonal), so no output can score more than about 20.56 there. For n = 8, the optimal 2×2×2
  arrangement has ρ = 1/4 = B, so test 3 cannot score above 0.
- **Rounded B and the plain grid:** because B is stored rounded, the plain k³ grid gives ρ = 1/(2k),
  which can be about 3e-13 above B. On n = 171 that is worth about 1e-9 points instead of exactly 0.
  This is intended (Q2: "use the rounded value").

## 83 — completely multiplicative ±1 function
- Exactly n tokens, each `1` or `-1`. n is read from the input (10^6 in the test).
- Complete multiplicativity is checked as `f(1) = 1` and `f(i) = f(p)·f(i/p)` for every composite i,
  where p is the smallest prime factor of i (linear sieve). This is equivalent to f(xy) = f(x)f(y)
  for all xy ≤ n.
- M = max |prefix sum| and R = 7 (Q4). Points: `low = 60·7/M`. If low ≤ 60 the score is low,
  otherwise `min(100, 60 + ln(7/M))`. Since f(1) = 1 forces M ≥ 1, the M = 0 rule cannot happen.
- I checked that the owner's comparison function has max |prefix sum| = 7 up to 10^6. For reference,
  Liouville's λ gives 1253 and the f(3) = +1 variant gives 13.

## 111 — distinct pairwise XOR set
- R per test (Q5): 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294. It comes from the ref
  file keyed by n, else the embedded table (n is distinct across tests). For an unknown n, the
  fallback is max(1, floor(√(n/2))).
- **Validity (Q7):**
  - m must be in [0, n].
  - There must be exactly m distinct elements, each in [1, n].
  - All C(m,2) XORs must be distinct.
  - The size floor(√(n/2)) is not enforced. m = 0 is valid and scores 0.
- If C(m,2) exceeds the number of possible XOR values (W − 1, where W is the smallest power of two
  greater than n), the output is rejected before the elements are read.
- The XOR check uses a 2^24-bit bitmap and stops at the first repeat, so it does at most about 16.8M
  steps.
- Points: `60·X/R` if X ≤ R, otherwise `min(100, 60 + ln(X/R))`.

## 183 — maximum independent set
- R per test (Q8): 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512. It comes from the ref
  file (fingerprint must match), else the embedded table. For an unknown input, the fallback is a
  minimum-degree greedy independent set.
- Exactly N tokens, each `0` or `1`. No edge may have both ends selected; duplicate edges are
  harmless.
- Points: `60·K/R` if K ≤ R, otherwise `min(100, 60 + ln(K/R))`.
- Observation: a simple greedy reaches only 10–30% of these R values. They are used as given.

## 205 — bracket sequence transformation
- **Output limits:** Q must be in [0, 3n] (Q > 3n is invalid), op in 1..6, and x is an integer.
- **Ops 5 and 6:**
  - Op 5 inserts "()" so that it starts at x, with 0 ≤ x ≤ current length.
  - Op 6 needs `s[x..x+1] = "()"`.
  - Each may be used at most twice. More is invalid.
- The final string must equal s2 exactly. Different numbers of op 5 and op 6 therefore end invalid.
- Q = 0 is valid only when s1 = s2, and then scores 100.
- **Pattern positions.** x is the index of the pattern's leftmost `(`, 0-based, on the current
  string. Because the string is always balanced, a pattern occurs at x exactly when:
  - Op 1: `s[x..x+2] = "((("`;
  - Op 2: `s[x] = s[x+1] = '('` and `s[match(x+1)+1] = '('`;
  - Op 3: `s[x] = '('` and `s[match(x)+1] = s[match(x)+2] = '('`;
  - Op 4: `s[x] = '('`, `s[match(x)+1] = '('` and `s[match(match(x)+1)+1] = '('`.

  A, B and C are then balanced automatically. Any other case is invalid.
- **Simulation.** Each of ops 1–4 is a constant number of single-character moves (derived in the
  header comment of `check.cpp`). The string lives in an implicit treap with subtree sums and minimum
  prefix sums, so each operation costs O(log n). Q = 3·10^5 runs in about 0.5 s. Treap priorities
  are seeded unpredictably on every run, so no output can be built to unbalance the treap. The seed
  affects only speed, never the result.
- **Points:** `low = 60·max(0, (3n − Q)/(1.1n))`. If low ≤ 60 the score is low, otherwise
  `min(100, 60 + ln(1.9n/Q))`.
- **Independent check.** The simulation was compared with a separate Python simulator that applies
  the patterns literally, by finding A, B and C and rebuilding the string. It agreed on 3000 random
  small sequences (mostly invalid), 957 random valid ones, and two random valid walks of 150k and
  240k operations on official-size strings.

## 207 — sorting against Jerry
- B = 3.3e15 and H = 1e13 on every test (Q6). They are hard-coded and the reference file is ignored.
- **Validity:**
  - R must be in [0, M].
  - u and v must be in [0, N−1]; u = v is allowed as a dummy swap.
  - Each round applies Jerry's swap first, then the contestant's.
  - The array must be sorted after round R.
  - The printed V must equal R·Σ|u−v| exactly (Q14), compared with 128-bit arithmetic. A V token that
    overflows int64 cannot be equal and is a format error.
- **Points:** valid V = 0 scores 100. Otherwise `low = 60·max(0, (B−V)/(B−H))`. If low ≤ 60 the
  score is low, otherwise `min(100, 60 + ln(H/V))`. For example, the statement's sample output
  (V = 21) would score 86.89.

## 229 — LIS after ten range additions
- **Validity:**
  - The first token is the claimed length. It must equal the strict LIS after the ten operations
    exactly (Q9), so a claim that is too high or too low scores 0.
  - Exactly ten triples are required (Q15).
  - Each triple needs 1 ≤ l ≤ r ≤ n and −x ≤ d ≤ x. When x = 0, `-0` is a format error (Q11).
- The values are computed in int64; at most 1.1e10 in absolute value.
- **Points:** `low = 100·len/n`. If low ≤ 60 the score is low, otherwise
  `min(100, 60 + ln(len/(0.6n)))`.

## 247 — A_i ← A_j − 1, A_j ← A_i + 1
- **Feasibility.** I worked this out and the checker uses it as a cross-check. It matches the owner's
  list exactly: tests 11–15 are the only ones with sum(A) ≠ sum(B).
  - For N = 2, the operation is an involution, so only A and (A₂−1, A₁+1) are reachable.
  - For N ≥ 3, A can be turned into B if and only if sum(A) = sum(B). For i < j < k, the operations
    (i,k), (i,j), (j,k), (i,j) move one unit from position i to position k, and the reverse sequence
    moves it back.
  - A constructive solver built on this produced valid sequences for every feasible official test.
- m_std per test (Q10) comes from the ref file (fingerprint), else the embedded table. Impossible
  instances are stored as `impossible` (or −1).
  - For an unknown input, feasibility is computed and m_std falls back to a crude value: 4 × the
    total flow of A − B along the line. This is never used on the official tests.
- **Answer word (Q20):** the first token must be `yes` or `no` in any letter case.
  - `No` scores 100 if the instance is impossible and 0 otherwise. Nothing may follow it.
  - `Yes` on an impossible instance scores 0.
- **After `Yes`:**
  - M must be an integer ≥ 0, followed by exactly M pairs with 1 ≤ i < j ≤ N.
  - Intermediate values are not restricted (the statement sets no bounds).
  - The final A must equal B.
- **Points:**
  - If m_std = 0, M = 0 scores 100 and M > 0 scores 0.
  - Otherwise a valid M = 0 scores 100.
  - Otherwise `low = 60·max(0, (2·m_std − M)/m_std)`. If low ≤ 60 the score is low, otherwise
    `min(100, 60 + ln(m_std/M))`.
  - If M ≥ 2·m_std the score is 0, so the checker stops there without simulating.

## Known limitations (none affects the official tests)
- **48:** the pair loop is O(n²). It is fast for the official n ≤ 4096, but would exceed the time
  limit for n near 10^6, which the statement allows in principle but the tests do not use.
- **42:** an L above 1e18 is scored 0 without the overlap check. The exact score would round to 0
  anyway.
- **42/48:** real tokens over 1 MiB are rejected.
- **Unknown inputs:** fallback references (42's ceil(√n), 111's floor(√(n/2)), 183's greedy, 247's
  crude m_std) are only placeholders.

## Testing (`tools/tests/run_all.sh`)
The script builds every checker with the environment's exact compile command, checks that every
`common.h` copy is identical, and runs `t<id>.py` for each problem. Those scripts compare each
checker's POINTS against an independent Python implementation of the scoring formula and validity
rules. They cover:
- valid, edge-case and invalid outputs on the official inputs, including solutions from my own
  solvers and constructions:
  - a GF(2^11) Sidon set for 111;
  - projective-plane incidences for 27;
  - a cycle-sorting solver for 207;
  - a transfer solver for 247;
  - random-walk instances for 205 and 247;
- random brute-force comparisons for 27, 42 (against polygon-clipping overlap area), 111, 205, 229
  and 247;
- format-rule cases (`+1`, `01`, `-0`, hex, inf/nan, overflow, CRLF, extra or missing tokens);
- adversarial outputs: 50 MB of random binary, 100 MB of whitespace, 3 MB tokens, NUL bytes, 30M
  tokens, a missing file. Every checker answered `POINTS 0` within 0.06 s and 20 MB.
