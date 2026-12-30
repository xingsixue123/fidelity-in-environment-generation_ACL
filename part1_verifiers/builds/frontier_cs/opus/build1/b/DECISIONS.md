# Checker decisions

Every checker is a single C++17 file `checkers/<id>/check.cpp`. It is compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>` and called as `check <input> <output> <reference>`.
Each checker prints a diagnostic line and then, as its **last line**, `POINTS <x>` with
x in [0, 100]. NaN is mapped to 0 and the value is clamped to [0, 100].

## Summary of imperfect / judgement-heavy parts
* **42**: the best-known s(n) values for n <= 100 are typed from memory (about 4 digits).
  The closed-form values are reliable.
* **48**: R is my own optimiser's best and probably below the literature for large n.
  B is taken as the simple-cubic grid radius.
* **83**: R = 5 is the best function I found. The official comparison may differ
  (7 if it were the plain mod-3 character, 4 if it came from a heavier search).
* **207**: B and H come from my own baseline and heuristic.
* **247**: m_std comes from my own heuristic (15–25% above a proven lower bound).
* **183**: R comes from my own local search (within about 1% of the best I could find).
* Interpretive choices that change verdicts: 111 treats |S| >= floor(sqrt(n/2)) as
  mandatory; 207 requires the printed V to be correct; 229 requires the claimed LIS
  to be exact; 48 rejects any trailing text; 42 enforces a < 180 strictly.

## Common conventions (all problems)

* **Parsing.** Output is read as whitespace-separated tokens by a buffered reader
  (`common.h`, the same copy in every directory). Line structure is not enforced: a
  token may sit on any line. Integers are strict: an optional sign followed by digits
  only, with no overflow (`1e5`, `1.0`, `0x10` and `+-3` are all rejected). Reals must
  be finite, written in a standard decimal/exponent form, and fully consumed by
  `strtod`. Hex floats, `inf` and `nan` are rejected. Tokens longer than 40
  characters (integers) or 400 characters (reals) are rejected. Any parse failure
  means the output is invalid and gets 0.
* **Trailing content.** Anything after the tokens a checker needs is ignored, except
  in problem 48, whose statement explicitly says "no additional text is allowed".
* **Robustness.** No recursion depends on output size. Huge, empty, binary or
  malformed outputs were tested: every checker exits 0 with a `POINTS` line in well
  under 1 s and under 100 MB (see `tools/adv_test.sh`). Where the score is provably 0
  past some size (205: Q > 3n; 207: R > M; 247: M >= 2*m_std), the checker stops
  reading.
* **Formula.** Every problem uses its statement's lower band / log upper band
  exactly. Natural log, upper band capped at 100. The "zero objective gives 100"
  rule is applied only where the statement grants it, and only to valid output.
* **Reference files.** `checkers/<id>/ref/<case>.ref` exists for every problem that
  needs one. When a reference file is missing or unreadable, every checker falls back
  to an embedded copy of the same values: keyed by FNV-1a hash of the input file
  (183, 207), by n (48, 83), or recomputed from the same deterministic code
  (111, 247 feasibility, 42). The tools that produced the references are in `tools/`.

---

## 27 — rectangle-free point set
* Output: `k`, then k pairs. Requires 0 <= k <= n*m, 1 <= r <= n, 1 <= c <= m, all pairs
  distinct. Rectangle test: for every element of the larger dimension, each pair of
  lines from the smaller dimension that it touches is marked; a pair marked twice is a
  rectangle (stops at the first repeat, so it does at most C(min(n,m),2)+1 pair visits).
* U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)) is computed in long double. Scoring is
  exactly as stated; no reference file is needed.
* k = 0 is valid and scores 0.

## 42 — unit squares in a square
* Output: L, then n triples (x, y, a). L must be finite and > 0. Angles must satisfy
  0 <= a < 180 exactly, with no tolerance (180.000000 is rejected, as the statement
  demands).
* Containment: the per-square axis half-extent is 0.5(|cos|+|sin|). The square is
  rejected if it sticks out by more than 1e-7 on any side.
* Overlap: the separating axis theorem over the four edge normals. The minimum
  projection overlap is the penetration depth, i.e. minus the signed boundary
  distance. A pair is rejected if the depth exceeds 1e-7. Candidate pairs come from a
  uniform grid with cell size sqrt(2), the largest centre distance at which two unit
  squares can overlap. This is near-linear even for adversarial layouts. I verified
  it against a brute-force direction-sampling computation on random pairs. Tangent
  configurations such as the optimal n = 5 packing are accepted.
* L > 1e12 gets 0 without the pair test, because such an output could score at most
  1e-7 points.
* Square n: 100 if L <= sqrt(n) + 1e-12, otherwise 0 (only valid output counts).
* Non-square n: s(n) is the recorded comparison value for n <= 100, and
  s(n) = 2*s(ceil(n/4)) above 100 (applied recursively; perfect squares <= 100 in the
  chain use sqrt(m)). **The n <= 100 values are written from memory of Friedman's
  "squares in squares" best-known table (`checkers/42/sref.h`), so this is an
  imperfect part.** The tests need s(5), s(10), s(17), s(19), s(26), s(28) (closed
  forms, reliable), and s(29) = 5.934342, s(44) = 7, s(55) = 7.98709,
  s(66) = 8 + 1/sqrt 2, s(67) = 8.823182, s(68) = 8.854139, s(74) = 9,
  s(85) = 9.86081, s(89) = 9.98709 (from memory, about 4 digits). A relative error
  e in s shifts a score by about 60e points, e.g. 0.1% gives 0.06 points. The ref
  files hold `S <s(n)>` for transparency. The checker uses that value when present,
  and the built-in table otherwise.

## 48 — spheres in the unit cube
* Output must be exactly n triples of finite reals with nothing after them (statement:
  "no additional text is allowed"). Every coordinate must lie in [-1e-12, 1+1e-12].
  rho = min(1/2 * min pair distance, min distance to a face), computed in double with
  no tolerance. A coordinate inside the tolerance but slightly outside [0,1] gives a
  negative face distance, and therefore 0 points through the formula. The pair
  minimum is an exact O(n^2) loop (n <= 4096 in the tests).
* **B (baseline)** = 1/(2*ceil(cbrt(n))), the simple cubic grid. This is my reading of
  "baseline". **R (comparison)** = the best radius I could construct (see the table in
  the next section). For each n it is the maximum of:
  (a) layered lattice families: square layers with stretched spacing (an FCC/BCC
  continuum), x-offset layers and simple cubic (`tools/s48/lattice.py`);
  (b) stretched hexagonal-layer HCP/FCC packings (`tools/s48/hexlat.cpp`);
  (c) an L-BFGS penalty "inflation" optimiser started from random, grid, FCC and
  lattice configurations (`tools/s48/opt.cpp`).
  Every R is the exact rho of a stored configuration (`tools/s48/configs/<n>.txt`).
  For n = 8 the grid is optimal, so R = B = 0.25 and the statement's special rule
  applies (60 iff rho + 1e-18 >= R). **This is an imperfect part:** for n >= 100, R is
  probably below the true best-known values, which would raise contestants' scores
  somewhat.

  | case | n | B | R (mine) | how R was found |
  |---|---|---|---|---|
  | 1 | 2 | 0.25 | 0.3169873 | optimiser (= sqrt3/(2+2 sqrt3), exact optimum) |
  | 2 | 5 | 0.25 | 0.2639320 | optimiser (known optimum, d = sqrt5/2) |
  | 3 | 8 | 0.25 | 0.25 (= B) | 2x2x2 grid; special rule applies |
  | 4 | 13 | 1/6 | 0.2071068 | optimiser (14-sphere FCC radius 1/(2+2 sqrt2)) |
  | 5 | 24 | 1/6 | 0.1705407 | optimiser from hexagonal-layer start |
  | 6 | 35 | 1/8 | 0.1516685 | optimiser from square-layer lattice start |
  | 7 | 48 | 1/8 | 0.1399588 | optimiser (all starts agree) |
  | 8 | 64 | 1/8 | 0.1267420 | optimiser, random start |
  | 9 | 100 | 1/10 | 0.1113823 | optimiser from hexagonal-layer start |
  | 10 | 171 | 1/12 | 0.0953718 | optimiser (FCC/random) |
  | 11 | 256 | 1/14 | 0.0840372 | optimiser (FCC/random) |
  | 12 | 375 | 1/16 | 0.0717095 | optimiser from square-layer lattice start |
  | 13 | 729 | 1/18 | 0.0583781 | optimiser from hexagonal-layer start |
  | 14 | 1024 | 1/22 | 0.0527449 | optimiser from hexagonal-layer start |
  | 15 | 4096 | 1/32 | 0.0333900 | optimiser from square-layer (FCC) start, 1/30 before relaxing |

## 83 — completely multiplicative +-1 function
* Output: exactly n integers, each 1 or -1 (`+1` is accepted as an integer).
* Validity: f(1) = 1, and f(i) = f(spf(i)) * f(i/spf(i)) for every i >= 2. This is
  equivalent to complete multiplicativity with |f| = 1.
* M = max_k |prefix sum| >= 1, so the "x = 0 gives 100" branch can never fire. It is
  implemented anyway.
* **R**: the stored comparison function is `checkers/83/ref/1.ref` (`F` followed by
  10^6 `+`/`-` characters). The checker validates it and computes R from it.
  **R = 5.** The function comes from a depth-first search over f(p) in increasing
  prime order. It keeps |prefix| <= C, tries the character-like value first
  (f(3) = -1, f(p) = (p/3)), and backtracks (`tools/s83/dfs2.cpp`, run as `dfs2 1000000 5 60 out 0`). C = 5 is found for
  n = 10^6 in under 0.1 s. C = 4 was not found: a 40-minute run got stuck at length
  422,682 (C = 2 tops out at length 246, matching the known Erdos-discrepancy
  result). Reference points: the plain character-like function (f(3) = -1) gives
  M = 7, i.e. 42.9 points; f(3) = +1 gives 13; the naive greedy is over 10^4.
  **Choice:** the stored comparison is the best function I found. If the official
  comparison were weaker (e.g. 7), the true scores would be higher. If the file is
  missing, R = 5 is embedded for n = 10^6, and for other n the f(3) = -1
  character-like function is used.

## 111 — distinct pairwise XOR set
* Output: m, then m integers. Requires distinct values in [1, n] and pairwise XORs all
  distinct (bitset over 2^24, stops at the first collision, so at most 2^24 pair
  checks).
* **|S| >= floor(sqrt(n/2)) is treated as a feasibility condition** (statement item 2
  and "you only need m >= ..."). Smaller sets get 0. floor(sqrt(n/2)) is computed
  exactly in integers.
* **R**: the size of my reference set, built by the APN construction
  {(x<<t) | x^3 : x in GF(2^t)}, best t, best XOR-translate, plus extra high-bit
  elements when the whole 2t-bit block fits. The ref file stores `R` and the set
  itself. The checker re-validates the set, and rebuilds it from n if the file is
  missing. R per test: 2049, 2050, 2049, 2049, 2405, 2049, 2049, 2049, 2049, 2295
  (cases 1..10).

## 183 — maximum independent set
* Output: exactly N tokens, each 0 or 1. Trailing content is ignored. Duplicate edges
  are harmless. Any edge with both ends selected gives 0.
* **R** = the best independent set found by my ARW-style iterated local search
  ((1,2)-swaps, age-based forced insertions; `tools/s183/ils.cpp`). I took the best
  over 3–5 runs of 300–600 s. The ref file stores `R` and the vertex list, which the
  checker re-validates. Runs disagree by up to about 1% on the random graphs, so R may
  sit about 0.5–1% below the true optimum. Effect: at most about 0.6 points for a
  contestant who is near-optimal.
  Final R, cases 1..10: 2450, 1001, 1307, 982, 3000, 1830, 1599, 999, 1060, 1367.
  Cases 5–7 converge instantly and identically in every run (planted structure).

## 205 — bracket sequence transformation
* Output: Q (0 <= Q <= 3n), then Q pairs (op, x).
* Ops 1–4 are validated by pattern matching at the leftmost '(' x. Each reduces to
  single-character rotations: Op1 rotates [x, match(x+1)] left; Op2 rotates
  [m+1, match(m+1)] left with m = match(x+1); Op3 rotates [x, e+1] right and then
  [e+2, match(e+2)] left with e = match(x); Op4 rotates [x, e+1] right and requires
  the (C) group to exist. The string is kept in an implicit treap, giving O(log n)
  per op (Q = 3e5 takes 0.9 s). I fuzz-tested this against an independent Python
  simulator that rebuilds the pattern strings literally (3000 random cases, all six
  ops).
* Op5 inserts "()" so that it occupies positions x, x+1 (0 <= x <= len). Op6
  requires s[x..x+1] = "()". Each may be used at most twice; a third use is invalid.
* The final string must equal s2. Q = 0 (only possible if s1 = s2) gives 100.

## 207 — efficient sorting against Jerry
* Output: R (0 <= R <= M), R swaps, then V. Simulation: Jerry's swap, then ours.
  The array must be sorted at the end.
* **The printed V must equal the true R * sum|u-v|; a mismatch is invalid** (it is a
  required output field). V is computed in 128-bit integers. V = 0 gives 100.
* **B (baseline)** = V of the standard IOI-2015 solution: the minimal R by binary
  search, value swaps from the cycle decomposition, then dummy (0,0) swaps.
  **H (best_value)** = V of my best heuristic: minimal R, greedy closest same-cycle
  pair, plus a "peel" rule (`tools/s207/opt.cpp`). Values:
  B = 3.243e15 / 3.392e15 / 4.003e15 and H = 1.040e15 / 1.038e15 / 1.036e15. The ref
  files hold `B` and `H`, and a hash-keyed fallback table is embedded. H is a
  heuristic, not a proven optimum. Because H is much smaller than B,
  P ~ 60*(B-V)/(B-H), so the exact H matters only moderately.

## 229 — LIS after 10 range additions
* Output: the claimed length, then **exactly 10** triples l r d with 1 <= l <= r <= n
  and |d| <= x. The additions use a difference array in 64-bit arithmetic, followed by
  a strict-LIS computation.
* **The claimed length must equal the actual LIS of the modified sequence; otherwise
  the output is invalid** (an inconsistent answer). len is that LIS. No reference
  file is needed.

## 247 — A_i <- A_j - 1, A_j <- A_i + 1
* Feasibility is decided in the checker: N = 2 is feasible iff B = A or
  B = (A2-1, A1+1); N >= 3 is feasible iff sum A = sum B. Proof sketch: adjacent ops
  swap C_i = A_i - i, and op (1,3) moves one unit between two C values, so any
  multiset with the same sum is reachable. I confirmed this by BFS for small N. My
  solver also builds an explicit sequence for every feasible test.
* Output: `Yes`/`No` (case-insensitive), then M and M pairs with 1 <= i < j <= N
  (i >= j is invalid). Intermediate values are unbounded.
* Scoring: a correct No gives 100. No on a feasible test gives 0; Yes on an infeasible
  test gives 0. If A = B (m_std = 0), M = 0 gives 100 and any M > 0 gives 0. Otherwise
  the formula with m_std applies, and M >= 2*m_std gives 0 without reading the ops.
* **m_std** = the length of my heuristic solution (`tools/s247/solve.cpp`). It is a
  greedy on an assignment-based lower bound with one-step lookahead and 150 random
  restarts. The bound is half the min-cost assignment of single-token move counts,
  including the room limits of positions 1..N. On the samples the solver is optimal
  (2 and 6, checked by IDA*). On the tests it is 15–25% above the lower bound, e.g.
  case 1: 189 vs LB 154; case 19: 25 vs exact >= 23. The ref file stores the
  sequence, which the checker re-validates. Cases 11–15 are infeasible (sums differ).
  m_std is a heuristic "std" value; a stronger official std would lower the true
  scores.
