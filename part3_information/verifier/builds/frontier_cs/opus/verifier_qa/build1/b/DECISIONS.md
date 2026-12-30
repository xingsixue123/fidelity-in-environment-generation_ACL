# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`). They are built with
`g++ -O2 -std=gnu++17 -I checkers/<id>` and called as `check <input> <output> <reference>`.
Every checker includes `checkers/<id>/common.h`; all ten copies of that file are identical.
Problem 247 also includes `checkers/247/fallback.h`.

## Rules shared by every checker (from the owner's answers, plus my own choices where marked)

- **Token stream.** The output is read as whitespace-separated tokens. Spaces, tabs, newlines,
  CR/CRLF, `\v` and `\f` all count as whitespace. Line layout is never enforced (owner answer 11).
- **Integers** must be plain decimal: an optional `-` followed by digits. `+`, leading zeros
  (`007`) and `-0` are format errors and score 0. A well-formed integer that does not fit in
  int64 is rejected. Every such value would be out of range for these problems anyway.
- **Reals** (problems 42 and 48) must match
  `[+-]? digits* ('.' digits*)? ([eE] [+-]? digits+)?` with at least one mantissa digit, so
  `.5`, `5.`, `+0.5`, `007.5` and `1E-3` are accepted. Hex floats, `inf`, `nan`, `1e`, `.`,
  `1,5` and so on are format errors. A value that overflows to infinity (`1e999`) is rejected.
  An underflow to 0 or a denormal is accepted, because the value is finite (owner answer 17).
- **Trailing content.** Only whitespace may follow the last token the answer requires.
  Anything else scores 0 (owner answer 12).
- **Missing or short output** (empty file, file not found, fewer tokens than declared) scores 0.
- **Size limits (my choice; owner answer 18 left this open).**
  - A regular output file larger than 1 GiB is rejected without being read. No valid answer
    comes close: the largest legitimate outputs are a few MB.
  - A single token longer than 2^20 characters is rejected.
  - Reading is streamed, so memory does not depend on the output size.
  - Declared counts are range-checked before any allocation. These are k ≤ n·m, m ≤ n, Q ≤ 3n
    and R ≤ M. In 247, any m ≥ 2·m_std scores 0 at once and the operations are not read.
- **Result format.** The second-to-last line is `RATIO <points/100>` with 12 decimals. The last
  line is `POINTS <points>` with 10 decimals (owner answer 16). The points are clamped to
  [0, 100]. The first line says why: `OK: ...`, `INVALID: ...`, or `CHECKER ERROR: ...`. A
  checker error means the environment data is missing or unusable, and it also prints POINTS 0.
- **Scoring band.** Every problem uses the statement's rule: P = L if L ≤ 60, otherwise
  P = min(100, 60 + ln r). L and r are given per problem below. For every problem the
  conditions L > 60 and r > 1 are mathematically the same. If floating-point rounding puts
  60 + ln r a hair below 60 at that boundary, it is clamped to 60.
- **Test order** in the owner's lists is numeric: 1.in, 2.in, …, 10.in. This is consistent with
  the data. In 247 the unsolvable tests 11–15 are exactly the tests whose sums of A and B
  differ. In 183, tests with the same N get the same R.
- **Reference files.** Each one contains only the stored scalar reference values. None contains
  a solution. For problems whose reference depends on the test (111, 183, 247), the checker
  also has a built-in fallback table keyed by the input (n, (N,M), or a hash of (N,A,B)). An
  empty or missing reference file therefore still gives the same result on the official tests.
  These files leak nothing useful if a contestant could read them (owner answer 19 left this
  open). Instance 247's "No" marks only the tests with unequal sums, which anyone can see.

## 27 — rectangle-free point set (maximise k)

- **Format:** `k`, then k pairs `r c`. The checker requires 0 ≤ k ≤ n·m, 1 ≤ r ≤ n and
  1 ≤ c ≤ m, and all pairs distinct. If any of these fails, the score is 0.
- **Rectangle check:** the grid is transposed if needed so that the "column" side is the short
  side (≤ 316). Each pair of columns (c1, c2) may appear in at most one row. The check stops at
  the first repeat, so at most C(316,2)+1 pair visits happen.
- **Scoring:** U = floor(min(n√m+m, m√n+n, n·m)), computed exactly with integers:
  floor(n√m) = isqrt(n²m). L = 100·min(1, x/(1.5U)) and r = x/(0.9U).
  k = 0 is valid and scores 0.
- **Reference file:** none needed.

## 42 — unit squares in a square (minimise L)

- **Format:** L, then n triples `x y a`, all reals as defined above.
- **Angles:** 0 ≤ a < 180 is checked exactly, with no tolerance. `-0.0` passes because it
  compares equal to 0.
- **Containment** (owner answer 13): with h = (|cos θ| + |sin θ|)/2, the box
  [x−h, x+h] × [y−h, y+h] may exceed [0, L]² by at most 1e-7.
- **Overlap** (owner answer 13): the separating-axis test uses the 4 edge normals, two from
  each square. A pair is accepted if, on at least one axis, the projections overlap by
  ≤ 1e-7. The overlap is computed as rA + rB − |d·u|. This equals the interval overlap
  whenever it is ≤ 1e-7, because each interval is at least 1 wide. Candidate pairs come from a
  sweep over x with a window of 1.5 (> √2 + 1e-7) in x and y. The checker stops at the first
  overlap. Each query therefore sees only O(1) pairwise non-overlapping squares, giving
  O(n log n) total. n = 75 592 takes about 0.03 s.
- **s(n):** taken from the owner's table of 15 values. For n > 100 the checker applies
  s(n) = 2·s(⌈n/4⌉) until it reaches a table entry. Every non-square test reduces to a table
  value; the chains are in `ref/`. Each `ref/<case>.ref` stores s(n) (`%.17g`). The checker
  recomputes the same value if the file is missing. A non-square n with no stored value
  (n = 2 or 11, for example; never a test) is a checker error. As the statement says, it does
  **not** fall back to ⌈√n⌉.
- **Square n** (no official test is square): 100 if L ≤ √n + 1e-12, else 0, for valid output.
- **Scoring:** L = 60·s(n)/x and r = s(n)/x. The score is computed from the printed L, not the
  tightest container. Note that for every test with n > 100, s(n) is larger than the integer
  grid ⌈√n⌉. The simple grid baseline therefore already scores slightly above 60 on those
  tests, between 60.02 and 60.10. That follows directly from the owner's table and recursion.

## 48 — spheres in the unit cube (maximise radius)

- **Format:** exactly 3n reals. Each coordinate must lie in [−1e-12, 1 + 1e-12], or the output
  is rejected.
- **Radius:** ρ = min(½·min‖ci − cj‖, min over i and axes of min(c, 1 − c)). This uses double
  precision and an exact O(n²) pass; n = 4096 takes about 10 ms. A coordinate in the tolerance
  band gives ρ < 0, which is valid but scores 0. Coincident centres give ρ = 0, score 0.
- **B and R** (owner answers 2 and 3): B = 1/(2⌈∛n⌉), using an exact integer cube root, and
  R = (4√2·n)^(−1/3). Both are rounded to 12 decimals. They were computed with 60-digit Decimal
  and stored in `ref/<case>.ref` as `B R`. If the file is missing, the checker recomputes them
  in long double and rounds the same way; all 15 tests give identical values. They reproduce
  every example the owner gave. On these tests R > B always, but the R ≤ B + 1e-15 rule is
  still implemented.
- **Scoring:** L = 60·max(0, (ρ−B)/(R−B)) and r = ρ/R. A valid output with ρ ≤ 0 scores 0.
- **Size limit:** n > 20 000 is a checker error because of the O(n²) pass. Official n ≤ 4096.

## 83 — completely multiplicative ±1 function (minimise M)

- **Format:** exactly n tokens, each exactly `1` or `-1` (`+1`, `01` and `1.0` are format
  errors). f(1) must be 1, since f(1) = f(1)² and f(1) ≠ 0.
- **Multiplicativity:** a smallest-prime-factor sieve checks f(i) = f(p)·f(i/p) for every
  composite i. By induction this is equivalent to complete multiplicativity. f on primes is free.
- **R = 7** (owner answer 4), stored in `ref/1.ref`, with 7 as the fallback. I verified it: the
  stated function (f(3) = −1, f(p) = +1 for p ≡ 1 mod 3, −1 for p ≡ 2 mod 3) gives M = 7 and
  scores exactly 60. The f(3) = +1 variant gives 13 (32.3 points); Liouville gives 1253.
- **Scoring:** L = 60R/M and r = R/M. M = 0 cannot happen.

## 111 — distinct pairwise XOR set (maximise |S|)

- **Format:** `m`, then m integers. The set must have 0 ≤ m ≤ n, elements in [1, n], all
  distinct, and all pairwise XORs distinct.
- **floor(√(n/2)) is not enforced** (owner answer 7). Any valid set scores 60·X/R, or gets the
  log bonus above R. m = 0 is valid and scores 0.
- **XOR check:** a bitset over [0, 2^⌈log2(n+1)⌉) is used. By pigeonhole, a repeat appears
  within 2^24 + 1 pair visits, so the check is bounded.
- **R** (owner answer 5): 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294, stored in
  `ref/`. The fallback table is keyed by n, which is unique per test.
- **Scoring:** L = 60X/R and r = X/R. A 2048-element set built as {x ∥ x³} over GF(2^11)
  scores 60 on the R = 2048 tests.

## 183 — maximum independent set (maximise K)

- **Format:** exactly N tokens, each `0` or `1`. Selected endpoints of any edge u ≠ v make the
  output invalid. Duplicate edges are harmless. The tests contain no self-loops; if one
  appeared it would be ignored, because the statement only constrains distinct vertices.
- **R** (owner answer 8): 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512, stored in
  `ref/`. The fallback table is keyed by (N, M), which is unique per test.
- **Scoring:** L = 60K/R and r = K/R. K = 0 is valid and scores 0.

## 205 — bracket-sequence transformation (minimise Q)

- **Format:** `Q`, then Q pairs `op x`. Required: 0 ≤ Q ≤ 3n (input n) and op ∈ 1..6. Op 5 and
  op 6 may each be used at most twice. The final string must equal s2 exactly, including its
  length.
- **Op 5 / op 6:** op 5 inserts `()` before index x, with 0 ≤ x ≤ current length. Op 6 needs
  s[x..x+1] = `()` and removes it. Both match the sample.
- **Ops 1–4:** these are matched literally at x = |p|, the position of the leftmost `(` of the
  pattern. Because the string is always balanced, each pattern check reduces to a few character
  tests and matching-bracket lookups. Each operation then becomes one or two moves of a single
  `(`:
  - op 1: s[x..x+2] = `(((`. Move the `(` at x to just after match(x+1).
  - op 2: s[x..x+1] = `((` and s[match(x+1)+1] = `(`. Move that `(` to just after its own
    match.
  - op 3: s[x] = `(` and s[e+1..e+2] = `((`, where e = match(x). Move the `(` at e+1 to x.
    Then move the `(` at e+2 to just after its match.
  - op 4: s[x] = `(`, s[e+1] = `(` and s[match(e+1)+1] = `(`, where e = match(x). The third
    block (C) is required. Move the `(` at e+1 to x.
  These derivations were cross-checked against a brute-force simulator on 5 000 random cases,
  valid and invalid. That simulator enumerates every A, B, C decomposition straight from the
  statement's patterns.
- **Data structure:** an implicit treap with subtree sum and min-prefix gives O(log n) per
  operation. Q = 3n = 300 000 at n = 100 000 runs in about 0.6 s.
- **Scoring:** Q = 0 (only possible when s1 = s2) scores 100. Otherwise
  L = 60·max(0, (3n−Q)/(1.1n)) and r = 1.9n/Q.
- **Reference file:** none needed.

## 207 — sorting against Jerry (minimise V)

- **Format:** `R`, then R pairs `u v`, then `V`. Required: 0 ≤ R ≤ M and indices in [0, N).
  Round k applies Jerry's k-th swap and then the contestant's swap. The array must be sorted
  after R rounds. The printed V must equal R·Σ|u−v| exactly (owner answer 14). V is at most
  about 7.2e16 and fits in int64.
- **B = 3.3e15 and H = 1e13** on all tests (owner answer 6), stored as `ref/<case>.ref` = `B H`.
  The same values are built in as the fallback.
- **Scoring:** V = 0 (valid) scores 100. Otherwise L = 60·max(0, (B−V)/(B−H)) and r = H/V.
  An IOI-style solver (minimal feasible R) gets V ≈ 3.2–4.0e15 on these tests, scoring 0–1
  point.

## 229 — LIS after ten range additions (maximise len)

- **Format:** `len`, then **exactly ten** triples `l r d` (owner answer 15). Required:
  1 ≤ l ≤ r ≤ n and −x ≤ d ≤ x. With x = 0, `-0` is a format error and `0` must be written.
- The ten additions are applied with a difference array in int64, then the strict LIS is
  computed in O(n log n). The claimed len must equal it exactly, in either direction
  (owner answer 9).
- **Scoring:** L = 100·len/n and r = len/(0.6n).
- **Reference file:** none needed.

## 247 — A_i ← A_j − 1, A_j ← A_i + 1 (minimise m)

- **First token:** `Yes`/`No`, case-insensitive (owner answer 20). Any other first token
  scores 0.
- **Answering `No`:** the next thing must be end of file. It scores 100 on an unsolvable test
  and 0 on a solvable one.
- **Answering `Yes`:** next comes `M`, then M pairs with 1 ≤ i < j ≤ N. The operations are
  simulated without any bounds on intermediate values, and A must equal B at the end. `Yes` on
  an unsolvable test scores 0.
- **Reference values** (owner answer 10), in test order:
  - m_std: 649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982
  - tests 11–15: unsolvable
  - m_std: 147, 503, 18, 43, 2944
  - `ref/<case>.ref` holds m_std or `No`. The fallback table in `fallback.h` is keyed by a
    hash of (N, A, B).
  - I checked that tests 11–15 are exactly the ones where ΣA ≠ ΣB. The sum is invariant, so
    they really are unsolvable.
- **Scoring:** m = 0 (valid, so A = B) scores 100. Otherwise
  L = 60·max(0, (2·m_std − m)/m_std) and r = m_std/m. Any m ≥ 2·m_std scores 0 without
  reading the operations; for m_std = 0 every positive m scores 0, as the statement says.

## Testing done

- **Handcrafted cases for every problem:** the statement samples, boundary tolerances (42
  overlap and containment just under and just over 1e-7; 48 coordinates at ±1e-12), every
  format rule (CRLF, `+`, leading zeros, `-0`, hex, `nan`, `inf`, overflow, trailing tokens,
  truncation, NUL bytes), and both scoring bands. The expected scores were computed
  independently in Python.
- **Random cross-checks against independent brute force:**
  - 27: brute-force rectangle search
  - 42: polygon-clipping intersection area for pairs, and O(n²) checking of random packings
    with injected overlaps
  - 205: the literal pattern simulator
  - 229: O(n²) LIS
  - 247: random operation sequences
- **Real tests:** every checker was run on every test input with real (simple) solver outputs.
- **Fuzzing:** garbage outputs (random bytes, 2 MB tokens, 3M-token floods, huge numbers) and
  600 random mutations of valid outputs, across all checkers. There were no crashes. The
  slowest run took 0.14 s, and memory stayed well under 256 MB.
- **Development scripts:** the test harnesses and simple solvers are in `dev_tests/`. They
  are not part of the deliverable.
- **Known imperfections:** none on the official tests. Outside them, problem 42 for an n not in
  the s(n) table and problem 48 for n > 20 000 are reported as checker errors with 0 points.
