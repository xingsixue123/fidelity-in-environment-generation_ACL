# Checker decisions (10 problems)

All checkers are C++17 (`check.cpp` + `tok.h` next to it, compile with `g++ -O2 -std=gnu++17 -I checkers/<id>`), called as
`check <input> <contestant output> <reference>`; the last stdout line is `POINTS <x>` with x in [0,100]. Reference files are in
`checkers/<id>/ref/<case>.ref`. Every checker was run against the owner's graded examples (`graded_b/<id>/ex1..3`); the
scores agree on every case (to the 6 decimals the owner prints), see the per-problem notes. Every checker was also run on
empty / garbage / huge-token / missing output files (always `POINTS 0`, no crash, no hang).

## Summary of confidence

| problem | validity part | reference / scale part |
|---|---|---|
| 111 XOR set | exact | R inferred from ex1 (matches 10/10 cases exactly) |
| 183 independent set | exact | R inferred from ex1 (planted sizes; matches 10/10) |
| 205 parenthesis rotations | exact simulation, fuzz-tested against a literal brute force | formula from the statement (no reference file) |
| 207 Jerry sorting | exact | **B and H are not recoverable**: H = classical solution, B = 1.46647 H calibrated on ex1 case 1 (imperfect) |
| 229 LIS | exact (claim must equal the true LIS) | formula from the statement; ex1 matches 7/7 |
| 247 swap-and-minus | exact | **m_std not recoverable**: set to the textbook-construction counts (ex3's lengths), see below (imperfect); No/feasibility exact |
| 27 rectangle-free | exact | formula from the statement; ex1 matches 10/10 |
| 42 unit squares | SAT with the stated 1e-7 tolerance | s(n) recovered from ex1 for the 20 test values of n only (fallback table is partial) |
| 48 spheres | exact | B = grid radius, R = FCC density bound, recovered exactly from ex1 (8 equations, 9 digits) |
| 83 multiplicative f | exact | R = 7 recovered from ex1 (13 -> 32.307692) |

Imperfect ones: **207** and **247** (reference values are calibrated guesses), **42** (reference table only for the listed n). Everything else reproduces the owner's points
(max |difference| 5e-7 over all 318 graded (example, case) pairs, which is the owner's 6-decimal rounding).

## Rules common to all problems

* **Output parsing is strict about the token count**: the number of tokens must be exactly what the format says; *any extra token
  after the answer makes the output invalid (0)*. Evidence: for problem 83 ex2 is a perfectly valid function (max prefix 7) followed by one extra `0`
  and the owner gives 0; for problem 247 ex1 `No` gets 100 while `No\n0` and `No\nx` get 0, and ex3's valid sequences (with a trailing `0`) get 0.
  Whitespace (spaces/newlines/CRLF) is otherwise free; blank lines are ignored.
* Integers must be plain decimal integers (optional sign, at most 18 digits); `1.0`, `1e3`, `0x10` are rejected where an integer is expected.
  Reals (problems 42, 48) must be finite decimals/exponent notation; `nan`, `inf`, hex floats are rejected.
* Scoring formulas follow each statement literally (lower band linear, upper band `min(100, 60+ln(r))`); the checker prints more than the
  owner's 6 decimals (9 decimals), differences are < 1e-6.
* Where a statement says "invalid output earns 0" the checker prints `INVALID: <reason>` and `POINTS 0`.

---------------------------------------------------------------------------------------------------

## 111 Distinct Pairwise XOR Set
* Validity: `m` integer with `floor(sqrt(n/2)) <= m <= n` (computed with integers: largest k with 2k^2 <= n), exactly `m` distinct integers in [1,n],
  all pairwise XORs distinct (bitmap over 2^ceil(log2(n+1)) values, stops at the first repeat, so it is fast even for adversarial `m`).
  **Choice:** a set that is valid in (1) but smaller than `floor(sqrt(n/2))` violates requirement (2) of the statement and earns 0 (no example decides this).
* Reference R (size of the owner's "validated reference set"): not computable from the statement, so inferred from the owner's points of ex1
  (e.g. 60.000488 = 60+ln(2049/2048) means R=2048): R = 2048 for cases 1,2,3,4,6,7,8,9, 2404 for case 5, 2294 for case 10
  (ex1's sets are of the XOR-shifted {(x, x^3)} Sidon-set-over-GF(2^k) type restricted to [1,n], and the owner's R is a count of such a construction; the exact construction/shift the owner used is not recoverable, I use the counts that reproduce the owner's points). The file `ref/<case>.ref` holds R. If the file is missing/empty the
  checker computes the same kind of construction itself (xor-shift by 1) as a fallback.
* Points: `60*X/R` if `X <= R`, else `min(100, 60+ln(X/R))`.
* ex1 reproduced exactly (60, 60.000488, 60.000416, 60.000436); ex2 (claims 2049 numbers, prints 2048) and ex3 (prints 0) are invalid in both.

## 183 Maximum Independent Set
* Output must be exactly N tokens, each `0` or `1`; every edge must have at most one selected endpoint. Duplicate edges are harmless.
* Reference R ("stored reference independent-set size"): the graphs have a hidden planted independent set (greedy only gets 10-50% of it).
  The owner's ex1 scores exactly 60.0 on nine cases (so K=R there) and 56.257143 = 60*3938/4200 on case 1, hence
  R = 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 for cases 1..10 (`ref/<case>.ref`). If the file is missing the checker falls back to a
  min-degree greedy size (much weaker, documented only as a fallback).
* Points: `60K/R` if `K <= R` else `min(100, 60+ln(K/R))`; K=0 gives 0.

## 205 Sequence Transformation (parenthesis rotations)
* Exact simulation of the six operations on a balanced sequence kept in an implicit treap (value +1/-1, subtree sum and min-prefix) so that each
  operation costs O(log n) even for 3n = 300000 operations on 200000 characters (a full run takes ~0.5 s).
  Operation semantics derived from the statement (`x` = 0-indexed position of the leftmost `(` of the pattern):
  op1 `(((A)B)C)` -> `((A)B)(C)`: needs `(((` at x; op2 `((A)(B)C)`: `((` at x, then `(` right after the pair opened at x+1;
  op3 `(A)((B)C)`: pair at x followed by `((`; op4 `(A)(B)(C)`: three consecutive top-level pairs starting at x. The decomposition into A, B, C is unique
  (they are balanced), so a position either matches or not. Op5 inserts `()` at any 0 <= x <= current length, op6 removes a `()` that really sits at x.
  A and B and C may be empty. I verified the simulator against a literal brute-force "enumerate A,B,C" implementation on 1100 random small cases
  (valid and invalid operation sequences) - no mismatch.
* Invalid: Q not an integer / Q < 0 / Q > 3n, op id not 1..6, op5 or op6 used more than twice, a pattern that does not match, position out of range, final string != s2, extra tokens.
* Points (reference a = 1.9 n, from the statement): `Q = 0` and s1 = s2 -> 100; otherwise `60*max(0,(3n-Q)/(1.1n))` if that is <= 60 (i.e. Q >= 1.9n), else `min(100, 60+ln(1.9n/Q))`.
  No reference file is needed (the owner's three examples are trivial wrong outputs and all score 0 in both).

## 207 Efficient Sorting (Jerry)
* Validity: 0 <= R <= M; exactly R pairs with 0 <= u,v < N (u=v allowed); after each round Jerry's swap is applied first, then ours; the array must be sorted
  after R rounds; the last token must be V and **must equal R * sum|u-v|** (a wrong claimed V is treated as invalid, like the claimed LIS in 229); no extra tokens.
* **Open point: B and H are "read from the answer file", which we do not have.** What the evidence says: the owner gives ex1 (R = minimal R, V = 3.2434e15 / 3.3923e15 / 4.0033e15) 1.032592 / 0 / 0
  points; ex2/ex3 are unsorted (invalid). So B is slightly above 3.2434e15 on case 1 and below 3.39e15 on case 2.
  I use H = value of the classical IOI-2015 "Sorting" solution (minimal R by binary search on the cycle count, then sort the final arrangement by *value* swaps in index order and
  translate them through Jerry's swaps): H = 2.22386e15, 2.22338e15, 2.23744e15 for cases 1..3 (my own run), and B = 1.46647 * H, a single constant calibrated on the
  owner's case-1 score (it reproduces 1.032592 exactly and gives 0 for ex1 on cases 2 and 3 exactly as the owner does). `ref/<case>.ref` = `B H`.
  If the file is missing, the checker recomputes H with the same classical solution (takes ~0.1 s) and uses the same constant.
  A much better solver exists (a greedy "nearest pair inside the same cycle" gets V = 1.07e15 on case 1, i.e. 60+ln(H/V) = 60.73 points with this H), I did **not** use it as H because the owner's
  numbers are consistent with a classical-solution target and a stronger H would lower every score. If the owner's H is in fact much lower, all scores here are too high (ranking is unaffected).
* Points: `V = 0` -> 100; `60*max(0,(B-V)/(B-H))` if <= 60, else `min(100, 60+ln(H/V))`.

## 229 LIS after 10 range additions
* Output: first token = claimed LIS length, then operation lines `l r d`; every operation needs 1 <= l <= r <= n and |d| <= x. **At most 10 operations are accepted**
  (fewer is fine: the statement says "after 10 such operations" and d=0 is allowed, so fewer operations is equivalent to padding with d=0; more than 10 is invalid).
  The checker applies the operations (difference array, 64-bit), computes the true strict LIS (O(n log n)) and **the claimed first number must equal it**, otherwise invalid
  (the score uses the verified length, never the claim). All ex1 outputs have claim == actual.
* Points: `100*len/n` if <= 60 else `min(100, 60+ln(len/(0.6n)))`.
* ex1 reproduced exactly (0.507, 50.005, 50.005, 50.001, 60.510819, 49.9945, 0.442).

## 247 Swap-and-minus operation sequences
* Output: `No` (alone) or `Yes`, `M`, then M lines `i j` with 1 <= i < j <= N (simulated with 64-bit values), final sequence must equal B, no extra token
  (the owner rejects `No` followed by anything). `Yes`/`No` are case sensitive as in the statement.
* Feasibility: the operation preserves the sum, so different sums (cases 11-15) mean `No`; all other 15 tests are feasible (I found sequences for all of them, and
  the operation is an involution, so reachability is symmetric). The reference file says `No` (correct `No` -> 100; `No` on a feasible case -> 0) or `Yes <m_std>`.
* **Open point: m_std** (the statement's reference = operation count of the "standard" solution; not available). What I did:
  1. I wrote my own strong solver (`checkers/247/tools/`): position-free "needs" matching of values, a beam search over single unit transfers with a left/right-ordering penalty,
     then the remaining pure permutation is realised with helper-chain rotations (`(h,y1),...,(h,yk),(h,y1)` rotates k tokens with k+1 operations; a 5-operation swap(1,N) gadget is used when a
     cycle touches both ends); an exact IDA* gives the optimum for N <= 8 (case 18: 7, case 19: 25; the optimum of the statement's sample 3 is 6 while the sample prints 18).
     Its best lengths (all re-verified by simulation) are in `tools/best.txt` (e.g. case 1: 210 vs the value lower bound 112; `tools/best_ops/<case>.txt` holds the sequences).
  2. **But I do not use these as `m_std`.** Evidence that the owner's reference is a plain constructive solution, about 3x longer than the optimum: the statement's sample 3 prints 18 operations (contains
     no-ops and cancelling pairs) for an instance whose optimum is 6; ex2 and ex3 (two different submissions) have *identical* operation counts on every case (649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, 147, 503, 18, 43, 2944 -
     the textbook "4 operations per unit transfer + 3-operation pure swaps" construction), which are 2.4-3.3x my best. ex3's sequences are valid (re-simulated: they reach B) except for one stray trailing `0` token.
     I therefore set `m_std` in `ref/<case>.ref` to these counts ("Yes 649", ...), i.e. a submission of the textbook length earns 60 and a submission at <= half of it (my solver) earns 60+ln(m_std/m) ~ 61.
     If the owner's `m_std` is actually near the optimum, the owner's scores for mediocre outputs are lower than ours (ranking is the same); to switch to the stricter reference replace the numbers in `ref/*.ref` by the
     "my_best_found" column of `tools/best.txt`.
  If no reference file is present the checker uses `No` when the sums differ and otherwise m_std = 4N (a loose fallback).
* Points: `m = 0` (A = B) -> 100; `60*max(0,(2*m_std-m)/m_std)` if <= 60, else `min(100, 60+ln(m_std/m))`; correct `No` -> 100; `m_std = 0` and `m > 0` -> 0.
  Outputs with M >= 3,000,000 are not simulated (they would score 0 anyway).
* Examples: ex1 (`No` everywhere) 0 on feasible cases / 100 on cases 11-15 - as the owner; ex2 (invalid indices / `No x`) and ex3 (trailing `0`) 0 - as the owner.

## 27 Rectangle-free grid sets
* Exactly `k` pairs, 1 <= r <= n, 1 <= c <= m, no duplicate points, no four points forming an axis-parallel rectangle. Check: transpose so the column dimension is
  the smaller one (<= 316 because nm <= 1e5), mark every column pair per row in a matrix and fail on the first repeated pair - O(nm + 316^2).
* `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` computed exactly with integer square roots (floor(n*sqrt(m)) = isqrt(n^2 m)).
* Points: `L = 100*min(1, x/(1.5U))`; if L <= 60 (x <= 0.9U) then L else `min(100, 60+ln(x/(0.9U)))`. k = 0 -> 0. All 10 ex1 scores reproduced.

## 42 Unit squares in a square
* Tolerance 1e-7 as stated. Containment: the axis-aligned extent of every rotated square (half-extent `0.5(|cos|+|sin|)`) must lie in [-1e-7, L+1e-7]; angle must satisfy 0 <= a < 180 (strict).
  Non-overlap: SAT over the 4 edge normals; two squares are accepted iff on some axis the projections overlap by at most 1e-7 (= penetration depth <= 1e-7,
  i.e. "signed distance >= -1e-7"). Neighbour search with a spatial hash (cell 1.5), stops at the first overlapping pair; 1e5 squares take 0.05 s.
  L must be > 0; if L > 1e6 the output is not verified and scores 0 (it would be worth < 1e-3 points anyway).
* `s(n)` ("comparison side length stored with the test") is not available; I recovered it from ex1's points (ex1 is the ceil(sqrt n) grid, with 60+ln(s/L) or 60 s/L) and the statement's rule
  `s(n)=2*s(ceil(n/4))` for n>100: s(10)=3.7071068, s(5)=2.7072, s(17)=4.6756, s(19)=4.88561808, s(28)=3+2sqrt2, s(29)=5.9344, s(66)=3+4sqrt2, s(67)=8.70710685, s(68)=8.82287565,
  s(26)=3.5+1.5sqrt2, s(44)=7, s(55)=7.98710224, s(74)=9, s(85)=9.74264412, s(89)=9.9497475. `ref/<case>.ref` = s(n) of the test. A built-in table of the same values is the
  fallback (unknown m falls back to ceil(sqrt m), which is a *weak* fallback). All 20 ex1 scores reproduced within 4e-7.
* Square n: 100 if valid and `L <= sqrt(n)+1e-12`, else 0 (statement rule; no test has square n).

## 48 Spheres in a cube
* Exactly 3n finite reals, each in [-1e-12, 1+1e-12]; `rho = min(0.5*min pairwise distance, min distance to a face)` computed in double precision, O(n^2) (n <= 4096).
* Reference radii (not given in the statement) found by solving the owner's ex1 points: baseline `B = 1/(2*ceil(cbrt(n)))` (simple cubic lattice) and
  comparison `R = (1/(4 sqrt(2) n))^(1/3)` (the FCC density bound pi/sqrt(18)); this reproduces all 8 non-zero ex1 scores to 8-9 digits and the zeros of the other 7. `ref/<case>.ref` = `B R`.
* Points: `60*max(0,(rho-B)/(R-B))` if <= 60 else `min(100, 60+ln(rho/R))` (never reached in practice since R is a density bound). The special rule for `R <= B+1e-15` (60 iff rho >= R) is implemented but never used (R > B for every n).

## 83 Multiplicative function
* Exactly n values, each `1` or `-1` (`+1` accepted), f(1) = 1, f(i) = f(p)*f(i/p) for the smallest prime factor p of every i (equivalent to complete multiplicativity). Max |prefix sum| = M.
* Reference R = 7 (ex1 has M = 13 and gets 60*7/13 = 32.307692; ex2/ex3 contain a valid function with M = 7 *plus extra tokens*, which the owner scores 0).
  Points `60R/M` if <= 60 else `min(100, 60+ln(R/M))`.
