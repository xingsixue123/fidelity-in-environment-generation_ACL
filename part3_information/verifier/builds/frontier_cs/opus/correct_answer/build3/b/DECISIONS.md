# Checker decisions

Every problem has `checkers/<id>/check.cpp` (C++17; it builds with `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Each directory also holds a copy of the shared helper `cklib.h`.
Where a reference value is needed, it is in `checkers/<id>/ref/<case>.ref` as `KEY value` lines; extra keys are provenance notes only.
The tools that produced the references are in `tools/gen/`, and the reference solutions they found are in `tools/out*/`.
Test scripts are `tools/robust.py` (adversarial outputs), `tools/semantic_tests.py` (hand-built cases) and `tools/gen/naive205.py` (differential test for 205).

## Conventions shared by all checkers

* **Output protocol.** The first stdout line is `OK ...`, `INVALID: <reason>` or `JUDGE ERROR: ...`. The last line is `POINTS x`, with x clamped to [0, 100] and printed to 10 decimals. Messages are reduced to printable ASCII, at most about 400 characters, because they may quote bytes from the contestant's output. The exit code is always 0.
* **Parsing.** The contestant's output is read as whitespace-separated tokens, streamed rather than loaded whole.
  * Line layout is not enforced; CRLF and extra blank lines are fine.
  * The output must contain exactly the tokens the format requires. A missing token, or any non-whitespace after the expected output, makes the output invalid.
  * Integers must match `[+-]?[0-9]+` and fit their stated range. `1.0`, `1e3` and overflowing numbers are rejected.
  * Reals accept anything `strtod` parses completely (decimal, exponent or hex-float), but must be finite. `nan` and `inf` are rejected.
  * Over-long tokens are rejected without being buffered.
* **Invalid output** (format violation, broken constraint, or wrong claimed value) scores 0.
* **Score formulas** follow the statements literally. The lower band and the logarithmic upper band `min(100, 60 + ln r)` meet at 60. Reference outputs score exactly 60; I checked this for every case that has a stored reference.
* **Reference values** come from my own solvers, run offline with far more time than contestants get. Each stored value belongs to a concrete output that the same checker accepts. The only exception is the literature values used for 42, explained below. A reference file should never be missing; if one is, the checker prints `JUDGE ERROR` and `POINTS 0`.
* **Resources.** The worst cases I measured on the real inputs:
  * 205 with Q = 3n operations: 1.4–2.3 s.
  * 111 with a 10^7-element output: 1.0 s and 69 MB.
  * Everything else: under 0.4 s and under 20 MB.

## 111 – Distinct pairwise XOR set
* Output is m, then m integers. Elements must be in [1, n] and pairwise distinct, and all m(m−1)/2 pairwise XORs must be distinct. XORs are tracked in a 2^⌈log2(n+1)⌉ bitset, with a pigeonhole short-cut that rejects m too large for the XOR space.
* **|S| ≥ floor(sqrt(n/2)) is enforced as a feasibility condition.** The statement lists it as condition 2 of a valid S, and its notes say "you only need m ≥ floor(sqrt(n/2))". floor(sqrt(n/2)) is computed exactly as the largest k with 2k² ≤ n.
* Score: L = 60·X/R. If L > 60, the score is min(100, 60 + ln(X/R)). X = 0 (only possible for n = 1) scores 0.
* Reference R: an algebraic Sidon set {(x≪q) ⊕ x³ : x ∈ GF(2^q)}, with the best q and XOR-translation, clipped to [1, n], then grown greedily over all of [1, n]. Values for cases 1–10: 2049, 2088, 2087, 2087, 2405, 2076, 2085, 2086, 2076, 2295. These are larger than the required floor(sqrt(n/2)) (1448–2219), which is what makes the lower band meaningful. If R equalled the requirement, every valid answer would score at least 60.
* Note: the provided reference solution outputs 2047 < 2048 = floor(sqrt(n/2)) on case 2 (n = 2^23), so it scores 0 there.

## 183 – Maximum independent set
* Output must be exactly N tokens, each 0 or 1. No edge may have both endpoints selected; duplicate edges are harmless.
* Score: P_low = 60·K/R; above 60 it becomes min(100, 60 + ln(K/R)). K = 0 scores 0.
* Reference R: the best of an iterated local search in the Andrade–Resende–Werneck style ((1,2)-swaps plus forced insertions). Each case got 60 s runs from 3 starts (two random degeneracy-order initialisations and the provided solution's output). Values: 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512. The graphs look like planted instances and the search never got past these values, but they are not proven optimal.

## 205 – Bracket sequence transformation
* Output is Q (0 ≤ Q ≤ 3n, otherwise invalid), then Q pairs `op x`. Operations are applied in order to the current string, which changes length after op5/op6.
* **Pattern semantics.** x is the index of the pattern's first character. Since A, B and C are balanced, the pattern is determined by x:
  * op1 needs `(((` at x;
  * op2 needs `((` at x, then `(` right after the match of x+1;
  * op3 needs `(` at x, then `((` right after its match;
  * op4 needs `(` at x, then `(` after its match, then `(` after that block's match. **The third block (C) must exist**, as the pattern says.
  * op5 inserts `()` at index x, for 0 ≤ x ≤ len.
  * op6 needs `()` at x and x+1.
  * Op5 and op6 may each be used at most twice.
  * The final string must equal s2. A length mismatch also fails.
* **Implementation.** An implicit treap holds the string, so each operation costs a constant number of O(log n) edits and matching-bracket queries. The edits are derived in the header comment of `check.cpp`. They were cross-checked against an independent Python simulator (`tools/gen/naive205.py`) that rebuilds the string literally from the extracted A, B, C. About 2,600 random small cases (valid and mutated) all agreed. The statement's sample gives Q = 3 and 60.64 points.
* **Score.** Q = 0 (valid only if s1 = s2) scores 100. Otherwise P_low = 60·max(0, (3n − Q)/(1.1n)); above 60 it becomes min(100, 60 + ln(1.9n/Q)). No reference file is needed.
* No reference solution was provided for this problem. I did not write a full solver; the checker was validated with randomly generated valid operation sequences, including full-size Q = 3n cases.

## 207 – Sorting against Jerry
* Output is R (0 ≤ R ≤ M), R pairs (u, v) in [0, N), and finally V. Each round applies Jerry's swap k, then the contestant's swap. The array must be sorted at the end.
* **The printed V must equal R·Σ|u−v|**; otherwise the output is invalid. A missing V line is invalid.
* Score: V = 0 scores 100 (for example R = 0 on an already-sorted array, or only dummy swaps). Otherwise P_low = 60·max(0, (B−V)/(B−H)); above 60 it becomes min(100, 60 + ln(H/V)). A degenerate reference with B ≤ H is handled (60 at H, log band below H, 0 above H), but it does not occur.
* **B (baseline)** is my own baseline solver at the minimal feasible R0 (found by binary search, as in the IOI 2015 solution). Each round it fixes the smallest mismatched position by swapping in the value that belongs there.
* **H (best_value)** is the best of my heuristics and the provided solution's output. My best heuristic is: in each round, take the cheapest swap between two positions in the same cycle of p ↦ pos[target(p)]. Pairs at distance ≤ 8 are tracked exactly; otherwise it falls back to the global cheapest (p, π(p)). Variants with extra rounds and skipping did not help.

  | case | B | H |
  |---|---|---|
  | 1 | 2697522973056030 | 1089965279875542 |
  | 2 | 2693021990663922 | 1091552438180346 |
  | 3 | 2706135243433875 | 1086709664664404 |

  **Imperfect:** H is a heuristic value about 8% better than the provided solution. A smarter end-game strategy could likely lower it, which would make the scores harsher.

## 229 – LIS after ten range additions
* Output is the claimed length, then exactly 10 lines `l r d` with 1 ≤ l ≤ r ≤ n and −x ≤ d ≤ x. Fewer or more operation lines are invalid ("The output should contain 11 lines"); d = 0 can be used for no-op lines. Values are applied in 64-bit arithmetic and the strict LIS is computed in O(n log n).
* **The claimed length (first line) must equal the LIS actually produced by the ten operations; otherwise the output is invalid.** The first line is the answer the format asks for, and a claim the operations do not achieve is a wrong answer. Scoring a contestant's claim directly would be exploitable.
* Score: P_low = 100·len/n; above 60 it becomes min(100, 60 + ln(len/(0.6n))). No reference file is needed.
* Note: the provided reference solution over-claims on cases 1, 6 and 7 (for example it claims 2204 while its operations give 1013), so it scores 0 on those.

## 247 – A_i ← A_j − 1, A_j ← A_i + 1
* **Feasibility is decided exactly inside the checker.**
  * N = 2: the reachable arrays are A itself and (A2 − 1, A1 + 1).
  * N ≥ 3: B is reachable iff sum(A) = sum(B).
  * Proof sketch: with c_k = A_k − k, an adjacent operation just swaps two c values. An operation on (i, i+2) moves one unit between two tokens, so any multiset with the same sum, in any order, is reachable.
  * I checked this by brute-force BFS for N ≤ 4. My solver also built explicit solutions for every feasible test.
  * Five tests (11–15) are infeasible.
* `Yes`/`No` are matched case-insensitively. A correct `No` scores 100 and must be followed by nothing. `Yes` on an infeasible case, or `No` on a feasible one, scores 0.
* After `Yes`: M, then M pairs with 1 ≤ i < j ≤ N (i = j and i > j are invalid). The operations are simulated in 64-bit arithmetic and must end exactly at B.
* Score:
  * M = 0 (possible only when A = B) scores 100.
  * If m_std = 0 (that is, A = B), any positive count scores 0.
  * Otherwise P_low = 60·max(0, (2m_std − m)/m_std); above 60 it becomes min(100, 60 + ln(m_std/m)).
  * Counts above 2·10^7 are not simulated: they score 0 when M ≥ 2m_std (or m_std = 0) and are rejected otherwise.
* **Reference m_std:** a Hungarian assignment of tokens to target positions using exact single-token hop distances, then greedy operations that make progress for both tokens, with one-step lookahead. It was run 24 times per case and the minimum kept. Values for the feasible cases:
  * 1–10: 200, 272, 315, 358, 353, 324, 235, 297, 316, 291
  * 16–20: 65, 176, 7, 25, 818

  These are 1.0–1.3× the assignment lower bound (case 18 meets the bound exactly). They are heuristic, not optimal.
* Note: the provided reference solution answers `No` on 14 of the 15 feasible instances, so it scores 0 on those. Its greedy breaks on the last two positions.

## 27 – Rectangle-free point set
* Output is k (0 ≤ k ≤ nm), then k distinct points inside the grid. Rectangle check: lay out the long side as lines and record every pair of short-side coordinates; a pair seen twice means a rectangle. This costs at most C(min(n,m), 2) + 1 pair insertions.
* U = floor(min(n√m + m, m√n + n, nm)), computed in long double; when √m is irrational the floor is unambiguous. Score: L = 100·min(1, x/(1.5U)); if L > 60 the score is min(100, 60 + ln(x/(0.9U))). k = 0 scores 0. No reference file is needed.

## 42 – Unit squares in a square
* Output is L, then n triples (x, y, angle in degrees).
  * Angles must satisfy 0 ≤ a < 180 exactly.
  * Containment: each square's outward violation, h − x etc. with h = (|cos| + |sin|)/2, must be ≤ 1e-7.
  * Overlap: the penetration depth of two squares is the minimum projected overlap over their four edge normals. A pair passes if that minimum is ≤ 1e-7, i.e. the signed boundary distance is ≥ −1e-7.
  * Neighbour search uses a 0.7-cell grid. Two centres in one cell are < 0.99 apart, so their squares overlap by more than 0.01 and the output is rejected immediately. Otherwise only cells within ±3 are compared.
  * L ≤ 0 is invalid. **L > 10^12 scores 0 without a geometry check**; its true score would be below 10^-7.
* Perfect-square n uses the exact rule: 100 if valid and L ≤ √n + 1e-12, otherwise 0 (no test has a square n).
* For other n the score is P = 60·s/L; if that exceeds 60 it becomes min(100, 60 + ln(s/L)). s is read from `ref/<case>.ref` (`S` key; the other keys document how it was derived). For n > 100, s(n) = 2·s(⌈n/4⌉) recursively, as the statement prescribes.
* **The s(n) table for n ≤ 100 is partly imperfect.** The statement asks for the recorded comparison values for n ≤ 100, i.e. the published best-known packings. I could not consult them (no web access), so the values come from three sources:
  * Literature values I am confident of, from memory: s(5) = 2 + 1/√2, s(10) = 3 + 1/√2, s(17) ≈ 4.6756, s(19) = 3 + 4√2/3, s(26) = (7 + 3√2)/2, s(28) = 3 + 2√2, s(29) ≈ 5.9344.
    * s(5) and s(10) I also constructed and validated.
    * s(17), s(19), s(26), s(28) and s(29) are not re-validated here.
  * Trivially exact grid values: s(44) = 7 and s(74) = 9.
  * Records I do not reliably remember, replaced by my own validated constructions (grid or diagonal-strip packings):
    * s(55) = 8
    * s(66) = s(67) = 8 + 1/√2
    * s(68) = 9
    * s(85) = 7√2
    * s(89) = 10

    These are upper bounds on the true records, so they make scores slightly lenient, by roughly 0.3–3% on the affected cases.
* The integer-grid baseline sometimes beats the recursive s(n) (for example n = 75592: 275 against 288). It then lands just above 60, which is what the statement implies.

## 48 – Spheres in the unit cube
* Output must be exactly n triples (3n finite reals), each coordinate in [−1e-12, 1 + 1e-12], with no other text. ρ = min(½·min pairwise distance, min distance to a face), computed in double precision with no tolerance. A coordinate within the 1e-12 slack can make ρ negative; that scores 0.
* Score:
  * If R ≤ B + 1e-15: 60 when ρ + 1e-18 ≥ R, otherwise 0.
  * Otherwise L = 60·max(0, (ρ − B)/(R − B)); if L > 60 the score is min(100, 60 + ln(ρ/R)).
* **B (baseline)** = 1/(2·⌈n^{1/3}⌉), the simple cubic-grid packing. This matches the "baseline" construction in the provided reference solution.
* **R (comparison)** = the best radius found, as computed by this checker on an actual output. Sources: a penalty-method optimiser (spread points in the cube to maximise the minimum distance, mapped to spheres), seeded from the provided reference solution's output, the cubic grid, and random starts, run for 240 s per seed with 2 seeds; plus the provided solution itself. I recovered the known optima for n = 2 (√3/(2 + 2√3)) and n = 5 (0.263932).

  | n | B | R |
  |---|---|---|
  | 2 | 0.25 | 0.31698729810778065 |
  | 5 | 0.25 | 0.2639320225002103 |
  | 8 | 0.25 | 0.25 (separate rule) |
  | 13 | 1/6 | 0.2071067811865475 |
  | 24 | 1/6 | 0.17054068646924264 |
  | 35 | 0.125 | 0.14936851195900988 |
  | 48 | 0.125 | 0.13995884403842798 |
  | 64 | 0.125 | 0.125 (separate rule) |
  | 100 | 0.1 | 0.11024060460577118 |
  | 171 | 1/12 | 0.09179866832673142 |
  | 256 | 1/14 | 0.0810325681700711 |
  | 375 | 0.0625 | 0.0724680920033736 |
  | 729 | 1/18 | 0.057857397528994874 |
  | 1024 | 1/22 | 0.05229877448508306 |
  | 4096 | 0.03125 | 0.033036199672859444 |

* **Separate rule (R ≤ B).** For n = 8 and n = 64 nothing better than the grid was found, so R = B and the separate rule applies: 60 iff ρ + 1e-18 ≥ R. The 2×2×2 and 4×4×4 grids use exact binary fractions, so a printed grid scores 60.
* **Rounding.** Grids with non-binary spacing can evaluate slightly below B (e.g. (2i+1)/6 gives 0.1666…663 < 1/6). They then score 0, as the statement's no-tolerance rule prescribes. Since L(B) = 0, they would earn nothing anyway.
* **Imperfect:** R for n ≥ 100 comes from a time-limited local optimiser (240 s per seed). The values are certainly improvable; a stronger R would lower scores in the lower band.

## 83 – Completely multiplicative ±1 function
* Output must be exactly n integers, each −1 or +1.
  * f(1) must be 1, because complete multiplicativity forces f(1) = f(1)².
  * For every composite i, f(i) = f(spf(i))·f(i/spf(i)), checked with a smallest-prime-factor sieve. Together these are equivalent to f(ab) = f(a)f(b) for all ab ≤ n.
* M = max over k of |Σ_{i≤k} f(i)| (M ≥ 1). Score: P = 60·R/M; above 60 it becomes min(100, 60 + ln(R/M)).
* **Reference R = 6.**
  * Starting point: f(p) = Legendre symbol (p/3) with f(3) = −1, which gives M = 7. The plain greedy gives 11178 and the provided solution 52.
  * A local search flipping single primes and pairs of large primes then reached M = 6.
  * Six 15-minute runs never reached M = 5, so R = 6 may not be optimal.
