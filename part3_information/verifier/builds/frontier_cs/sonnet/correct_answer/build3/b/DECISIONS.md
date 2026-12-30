# Checker decisions

Layout: `checkers/<id>/check.cpp` (+ a copy of `common.h`) and, where a reference value is needed,
`checkers/<id>/ref/<case>.ref`.  Compile: `g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`.
Call: `check <input> <contestant output> <reference file>`; last stdout line is `POINTS x`, x in [0,100].

Conventions shared by all checkers
* Several statements say "the checker reports P/100".  The harness wants a number in [0,100], so the checker prints P itself (0..100).
* Parsing is token based (any whitespace layout, CRLF fine).  Numbers must be well formed (integers: `[+-]?digits`, reals: C `strtod` syntax, finite).
  **Extra tokens after the expected output make the output invalid** (score 0), as do missing tokens, non-numeric junk, NaN/Inf.
  Contestant output larger than 96 MB is rejected.  Every checker wraps its work in try/catch (bad_alloc -> 0), reads a bounded amount, and runs in well under 10 s.
* Every score uses the statement's formula literally: lower band `P_low` while the value is not better than the reference, `min(100, 60 + ln(r))` above it.
* If a reference file is absent/empty, each checker falls back to something sensible (noted per problem) so it never crashes.  All 10 official ref sets are provided where needed.
* Anything left open by a statement is listed below.  Items marked **(judgement)** are the ones most likely to differ from the hidden original.

## Status summary (all 10 problems have a working checker)

| id | validity rules | reference value used | how reliable the reference is |
|----|----------------|----------------------|-------------------------------|
| 27 | exact | closed form from statement (no file) | exact |
| 42 | exact (SAT, eps 1e-7) | table s(n) from memory of best-known squares-in-squares values, recursion for n>100 | approximate (~1%); weakest reference |
| 48 | exact | R,B per test from my packings | R is a good but not proven-best packing (n=64,100,375..4096 may be improvable 0.5-3%) |
| 83 | exact | R = 4 (my DFS search) | strongest value I could certify; hidden one may be larger |
| 111 | exact; size >= floor(sqrt(n/2)) enforced | algebraic Sidon-set size (2048/2294/2405) | a natural reference, but not necessarily the hidden one |
| 183 | exact | sizes found by NuMVC (proven optimal for 5,6,7) | very reliable |
| 205 | exact (treap simulation) | closed form from statement (no file) | exact |
| 207 | exact | B = classical solution, H = my best heuristic | H is a heuristic best; hidden best_value unknown |
| 229 | exact (real LIS recomputed) | closed form from statement (no file) | exact |
| 247 | exact; feasibility rule proven by brute force + constructive certificates | m_std = best of my randomised solver runs | heuristic (about 10% seed-to-seed spread) |

The solver submissions that were supplied as "correct answers" were used only as sample contestants.  They are NOT all correct: the 229 solver over-claims the LIS on tests 1, 6, 7 (score 0 here), the 247 solver prints `No` on 14 feasible tests, the 111 solver is one element short at n=8388608.
Tools used to build references (sources in `tools/`, big outputs in `ref_work/`): `mkref111.cpp`, `solve207.cpp`, `solve247.cpp`, `gen205.cpp` (stress generator), fuzz scripts in `tools/tests/`; the MIS references (`ref_work/183`), the sphere radii (`ref_work/48`) and the multiplicative function (`ref_work/83`) come with their own sources/READMEs.

## 27 - rectangle-free point set in an n x m grid
* Valid = k in [0,nm], exactly k distinct in-range points, no 4 corners of an axis-parallel rectangle (checked with a pair-table over the shorter dimension; exact, O(points)).
* Score: `U = floor(min(n sqrt m + m, m sqrt n + n, nm))` (long double, +1e-9 before floor), `a=0.9U`, `L=100 min(1, x/(1.5U))`; `P=L` if `L<=60` else `min(100,60+ln(x/a))`.  No ref file.

## 42 - unit squares in a square container
* Output: `L`, then n lines `x y a`.  Claimed `L` is the objective; containment is checked against it.  eps=1e-7: containment violation <= eps, and two squares are disjoint if the SAT penetration depth (min over the 4 edge-normal axes of overlap) is <= 1e-7 (equivalent to "signed distance >= -1e-7").  Spatial hash, exact pair test.
* Angle must lie in [0,180).  **(judgement)** I tolerate 1e-6 outside that interval (an output rounded to `180.000000` is geometrically angle 0 and should not be rejected); `L` must be in (0,1e7].
* Reference `s(n)`: statement says it is the stored value for n<=100 and `2*s(ceil(n/4))` beyond.  The stored table is not available, so `s(n)` for n<=56 is the best-known "squares in squares" side length as I remember it (exact closed forms where known: 5: 2+1/sqrt2, 10: 3+1/sqrt2, 19: 3+4sqrt2/3, 26: 7/2+3sqrt2/2, 28: 3+2sqrt2, trivial ceil(sqrt n) packings inside the "k^2-k <= n" ranges, 17: 4.6755, 29: 5.9345, 55: 7.9871 ...).  For 57..100 **(judgement)**: trivial value `k=ceil(sqrt n)` when `n >= k^2-k`, else the fit `(1+sqrt(4n-1))/2` (matches the known values at n=26,37,50,65 to ~1%).  Values used for the official tests (see `s_table` below) are accurate to roughly 1%, which moves a score by < 1 point.  Square n use the exact-target rule (none of the official n is a perfect square).
* The third argument (reference file) is ignored for this problem; `s(n)` is built into the checker.
* s(n) used: n=5 2.7071, 10 3.7071, 17 4.6755, 19 4.8856, 28 5.8284, 29 5.9345, 67 8.6701, 68 8.7310, 89 9.9207, 217 15.9742, 264 17.2173, 406 22.4853, 703 28, 1085 34.9242, 1780 46.6274, 1798 47.4763, 16937 138.7211, 17231 139.6966, 21647 155.2956, 75592 288.

## 48 - sphere packing in the unit cube
* r(C)=min(0.5 min pair distance, min distance to a face) exactly as in the statement (O(n^2) for n<=20000, grid beyond).  Exactly n triples, finite numbers, each coordinate in [-1e-12, 1+1e-12] (statement tolerance); a coordinate slightly below 0 gives a non-positive radius and 0 points.
* Ref file: `R B` per test.  `B` = simple cubic arrangement `1/(2*ceil(cbrt n))` (the statement does not say how its baseline is built; this is the natural one).  `R` = best radius found by my own multi-start optimiser / lattice constructions (see `ref_work/48`, every value is realised by a packing that was re-verified with an independent program).  Table below.
  Table (n: R, B): 2: 0.316987298107781, 0.25 | 5: 0.26393202250021, 0.25 | 8: 0.25, 0.25 | 13: 0.207106781186547, 0.166666666666667 | 24: 0.170540688701054, 0.166666666666667 | 35: 0.151668522645212, 0.125 | 48: 0.139958844038428, 0.125 | 64: 0.126743336257522, 0.125 | 100: 0.11138234751248, 0.1 | 171: 0.095371784915273, 0.0833333333333333 | 256: 0.0840371801767198, 0.0714285714285714 | 375: 0.0715817289417327, 0.0625 | 729: 0.0580168355232809, 0.0555555555555556 | 1024: 0.0527132491143561, 0.0454545454545455 | 4096: 0.0337611855697105, 0.03125.
  Quality: n=2,5,8,13 are exact/known optima; 24, 35, 48 reproduced from several random starts; 171/256 are exact FCC boxes; 64 and 100 are probably improvable by ~1% and 375/729/1024/4096 (lattice + relaxation) by 0.5-3%.  **(judgement)** the hidden stored radii may be somewhat different; because `L(x)=60 (x-B)/(R-B)` uses a small `R-B` (1.4% for n=64), such differences move scores noticeably only for those tests.
* `R <= B + 1e-15` branch (only n=8): 60 if `rho + tol >= R` else 0.  **(judgement)** tol = 1e-12 instead of the statement's 1e-18, because 1e-18 is below the double resolution of values like 0.25/0.0556 (an exactly correct construction could otherwise be rejected through rounding).
* Fallback with no ref: `B=R=cubic radius`.

## 83 - completely multiplicative +-1 function, n = 1e6
* Exactly n tokens, each `1`, `+1` or `-1`.  Complete multiplicativity is verified with a linear sieve: f(1)=1 and `f(m)=f(spf(m))*f(m/spf(m))` for all m>=2 (equivalent to f(xy)=f(x)f(y) for all x,y; checked by induction).  M = max |prefix sum|.
* Reference `R = 4`: best function I could construct (DFS over prime values with cap 4, found by a helper search, independently re-verified by my checker; classical `(p/3)`-function gives 13, the f(3)=-1 variant 7).  **(judgement)** the hidden "comparison function" may be weaker; R=4 is the strongest value I know how to certify.  Score: `60 R/M` for M>=R, `60+ln(R/M)` below.  Fallback with no ref: R = value of the (p/3) function.

## 111 - set with pairwise distinct XORs
* Output `m` then m integers in [1,n], distinct, all pairwise XORs distinct (bitmap, early exit, O(2^k) worst case).  **(judgement)** `m < floor(sqrt(n/2))` is invalid (score 0): condition 2) of the statement is part of the feasibility definition ("only need m >= ..."); the statement's scoring talks about the "submitted valid XOR-set size".
* Reference `R`: size of the "validated reference set".  The statement does not provide it, so I built it: the algebraic Sidon set `{(x<<p) | (x^3 xor 1) : x in GF(2^p)}` truncated to values <= n, best p in 2..12, brute-force validated (`tools/mkref111.cpp`).  R = 2048 for n < 9.2e6 (p=11) and 2294/2405 for the two tests above that (p=12).  Note that for n=8388608 R equals the guaranteed threshold, for other tests threshold <= R (a threshold-only answer earns ~42-59 points).
* Fallback with no ref: the checker recomputes the same construction itself.

## 183 - maximum independent set
* Exactly N tokens each `0`/`1`, no chosen pair adjacent.  `K` = number of ones.  Reference `R` from `ref/<case>.ref`: sizes found by NuMVC / ARW local search (and proven optimal for graphs 5,6,7 through a bipartite-matching argument; graphs 1-4,8-10 contain a planted independent set of size floor(0.42 N) which many independent runs could not beat): 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
* Score: `60 K/R` for K<=R, `min(100, 60+ln(K/R))` above.  Fallback with no ref: size of a min-degree greedy set.

## 205 - bracket sequence transformation
* Exact simulation (implicit treap with prefix-sum aggregates, O(log n) per operation).  Ops 1-4 all produce `((A)B)(C)`; the decomposition of each pattern is unique once `x` (position of its first '(') is fixed (verified by brute force over all decompositions on thousands of random small cases, no ambiguity ever occurred), so the operation is applied as at most 2 deletions + 2 insertions of '('.  Positions are 0-indexed; op5 `x` = index where the new "()" starts (0..len), op6 `x` = index of the "()" to delete.
* Invalid: Q>3n, op id outside 1..6, op5/op6 used more than twice, pattern not present, op5/op6 out of range, final string != s2, extra tokens.
* Score: Q=0 -> 100 (only possible if s1==s2); otherwise `P_low=60 max(0,(3n-Q)/(1.1n))`, and if `P_low>60` (Q<1.9n) `min(100,60+ln(1.9n/Q))`.  No ref file.
* Validated against a naive string simulator (random sequences incl. corrupted ones) and a 300k-operation, n=100000 stress run (0.8 s).

## 207 - sorting game against Jerry
* Output `R`, R lines `u v`, then `V`.  `0<=R<=M`, indices in [0,N); Jerry's swap k is applied before our swap k; the array must be sorted after R rounds.  **(judgement)** The final `V` line is required and must equal `R * sum|u-v|` (recomputed in 64 bit); a mismatch or a missing line makes the output invalid.
* Ref file `B H`: `H` (= "best_value") and `B` (baseline).  Not given by the statement, so computed by me (`tools/solve207.cpp`):
  `B` = the classical cost-oblivious solution (minimal R by binary search, fix the final permutation with value swaps in index order),
  `H` = best of a heuristic that always splits a cycle of the mismatch permutation with the globally cheapest adjacent same-cycle pair (R from R0 upward, several slack thresholds; minimal R was best).  Values (cases 1,2,3): B = 2.2239e15, 2.2234e15, 2.2374e15; H = 1.0712e15, 1.0703e15, 1.0659e15 (R = 199983/199986/199991, i.e. the minimal R).  Extra slack (larger R) never helped because the cost is dominated by the last, small cycles.  The reference solver supplied with the task scores ~54 under these refs.
* Score: V=0 -> 100; `P_low=60 max(0,(B-V)/(B-H))`; if `P_low>60` (V<H) `min(100,60+ln(H/V))`.  If B<=H (degenerate) only V<=H earns points.  Fallback with no ref: 60 for a valid output.

## 229 - ten range additions, maximise LIS
* First line = claimed LIS, then up to 10 lines `l r d` (1<=l<=r<=n, |d|<=x).  **(judgement)** Fewer than 10 operations are accepted (padding with d=0 changes nothing); more than 10 is invalid.  The score uses the **actual** strict LIS recomputed by the checker.  A claim larger than the real LIS is invalid (score 0); a smaller claim is tolerated.  (The reference solver supplied with the task overclaims on 3 of 7 tests.)
* Score: `P_low = 100 len/n`; for `len > 0.6 n`: `min(100, 60 + ln(len/(0.6n)))` (so the maximum possible is ~60.5, as written in the statement).  No ref file.

## 247 - A -> B with (A_i, A_j) <- (A_j - 1, A_i + 1)
* Feasibility, derived by exhaustive BFS on small instances (N=2,3,4 with values up to 7; all equal-sum pairs reachable for N>=3) and confirmed constructively for every official feasible test: instance is feasible iff `sum A = sum B` and (`N>=3`, or `A==B`, or `N==2` and `B=(A2-1,A1+1)`).  **The reference solver supplied with the task answers "No" on 14 feasible official tests, so it must not be trusted for feasibility.**
* Output `Yes`/`No` (case-insensitive).  Correct `No` -> 100; `No` on a feasible instance or `Yes` on an infeasible one -> 0.  `Yes`: M then M pairs with `1<=i<j<=N`, simulated exactly (int64); final sequence must equal B.
* `m_std` (ref file, number or `NO`): best count found by my own solver (`tools/solve247.cpp`: fix targets one at a time by moving a token along a shortest (position,value) path through the still-free positions, adaptive/random orders, exact BFS for the last 3 positions; hundreds of randomised runs, min taken; every sequence re-validated by the checker).  Tests 11-15 have `sum A != sum B` -> NO.  m_std for cases 1..20: 360 479 592 677 697 624 432 583 600 585 NO NO NO NO NO 60 262 7 29 1654 (best over 10 seeds x 500-1200 randomised tries; the spread between seeds is about 10%, so treat m_std as accurate to that level).  For comparison the statement's own sample 3 uses 18 operations where this solver finds 6.
* Score: m=0 -> 100; m_std=0 -> positive m gets 0; `P_low=60 max(0,(2 m_std - m)/m_std)`, and `min(100, 60+ln(m_std/m))` when m<m_std.  Fallback with no ref: 60.
