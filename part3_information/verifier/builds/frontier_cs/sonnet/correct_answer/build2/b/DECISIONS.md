# Checker decisions

All ten problems have a checker in `checkers/<id>/check.cpp` (C++17, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`). Every checker prints diagnostics first and
`POINTS <x>` as the very last line (x in [0,100]).  Reference values live in `checkers/<id>/ref/<case>.ref`
(one file per test, same case name as the input); problems that need none (27, 229, 205) have an empty `ref/`.
Helper programs that produced the reference values and tested the checkers are in `tools/`.

## Rules shared by every checker

* **Parsing.**  The contestant file is read as a stream of whitespace-separated tokens (line structure is *not*
  enforced; `\r\n` is fine).  The token count must match the format exactly: missing tokens, **extra
  tokens after the last required one** and malformed numbers (`1.5` where an integer is required, `nan`, `inf`,
  hex floats, tokens longer than 100 chars, leading garbage) are all invalid -> 0.  Integers may carry a
  leading `+`/`-` and leading zeros.  Reals are plain decimal or scientific notation and must be finite.
* **Robustness.**  Output is never loaded as a whole; reading stops at the first violation, so empty /
  huge / binary files cannot hang or crash the checker (tested with random binary data on all ten).  A missing
  or unreadable contestant file is invalid.  A missing / empty reference file falls back to a documented default.
* **Scoring shape.**  All problems use the same shape from the statements: lower band `P_low` linear in the
  ratio to the reference, and `P = min(100, 60 + ln(r))` above the 60-point reference.  The formulas are
  implemented literally; the 60-point boundary is continuous in every problem, so `<=` vs `<` does not matter.
* **Invalid output = 0 points**, printed with a one-line reason before `POINTS 0`.
* Claimed/derived values that the format asks the contestant to print (claimed LIS length in 229, the final `V`
  in 207) are **checked against the recomputed value and must match**; a mismatch is treated as invalid output
  (the statement defines them as part of the answer, so a wrong value is a wrong answer).  If the true
  checker is more lenient (scores the recomputed value), those outputs would earn points here but not there --
  this is the single most consequential strictness choice in the set.

---

## 27 - rectangle-free grid points (no reference file)
* Format: `k` then exactly `k` pairs `r c`, 1<=r<=n, 1<=c<=m, all distinct, 0<=k<=n*m.
* Rectangle test: pairs of columns (or rows, whichever dimension is smaller, <=316) are marked per line; a
  repeated pair means four corners.  Work is bounded by C(min(n,m),2)+1 pair visits, so adversarial dense
  outputs end quickly.
* Score: `U=floor(min(n sqrt m + m, m sqrt n + n, nm))` (computed in long double, `+1e-9` before the floor so
  perfect squares are not floored one too low), `a=0.9U`, `L=100*min(1,max(0,x/(1.5U)))`; `P=L` if `L<=60`
  else `min(100,60+ln(x/a))`.  `k=0` scores 0.

## 42 - unit squares in a square (reference = s(n))
* Format: `L` then `n` triples `x y a`; `a` must satisfy `0<=a<180` (180 and negatives are invalid).
  The claimed `L` is the container side used for validity *and* scoring (I do not shrink it to the actual
  bounding box).  `L<=0` invalid; `L>1e7` is scored 0.
* Containment: `max(h-x, x+h-L, h-y, y+h-L) <= 1e-7`, `h=0.5(|cos a|+|sin a|)`.
* Overlap: grid broad phase (cell 1.5) + separating-axis test on the 4 edge normals; the penetration depth
  (smallest overlap over the four axes, `<=0` meaning separated) must be `<= 1e-7`.
* Perfect-square `n`: 100 if `L<=sqrt(n)+1e-12`, else 0 (no test uses a square n, rule implemented anyway).
* Reference `s(n)`: file `ref/<case>.ref`; the same numbers are embedded in `ref_table.h` and used if the file
  is missing.  For n>100 `s(n)=2*s(ceil(n/4))` (recursively, as the statement says); for n<=100 I used
  the best-known side lengths from the packing literature as far as I remember them: 5, 10, 17, 19, 26,
  28, 29 (standard published values 2+1/sqrt2, 3+1/sqrt2, 4.6756, 3+4sqrt2/3, 3.5+1.5sqrt2, 3+2sqrt2, 5.9344),
  s(44)=7, s(55)=7.9871, s(74)=9.  **Values that I could not recall exactly and set conservatively (slightly
  above the true best known): s(66)=s(67)=8+1/sqrt2 (Goebel-type upper bound), s(68)=8.85, s(85)=9+1/sqrt2
  (Goebel-type bound), s(89)=9.95.**  These five feed 8 of the 20 tests (n=67, 68, 89, 264, 1085, 16937, 17231,
  21647), so those tests may be off by about +-1 % in the reference (+-0.6 point for a submission below it).
  Any n<=100 outside the table falls back to `ceil(sqrt n)`.

## 48 - sphere packing in the unit cube (reference "B R")
* Format: exactly `n` triples of finite reals, each coordinate in `[-1e-12, 1+1e-12]` (the statement's absolute
  tolerance); anything else invalid.  Radius `rho=min(0.5*min pair distance, min wall distance)` in double
  precision (sorted-sweep nearest pair, exact up to rounding).  `rho<=0` (duplicates, coordinates beyond the
  face) scores 0.
* Score: `L=60*max(0,(rho-B)/(R-B))`, `P=L` if `L<=60` else `min(100,60+ln(rho/R))`; if `R<=B+1e-15` the
  binary rule (60 if `rho+1e-18>=R`, else 0).
* `B` = radius of the simple-cubic baseline `1/(2*ceil(cbrt n))`.
* `R` = best radius I could construct: best of (a) simple-cubic, FCC and BCC lattice cut-outs in an anisotropic
  box with arbitrary per-axis cell counts (half-cell granularity), (b) FIRE-based inflation polishing from lattice starts and random
  starts (tools/pack48.cpp).  The reference values are *my own* constructions, not Packomania records, so a
  strong submission can exceed 60.  For n=8, R=B=0.25 (cube corners), so that test is the binary rule.
  Stored values (tests 1..15, in test order):
```
  n:   2, 5, 8, 13, 24, 35, 48, 64, 100, 171, 256, 375, 729, 1024, 4096
  R:   0.31699, 0.26393, 0.25000, 0.20711, 0.16939, 0.15167, 0.13996, 0.12645, 0.11138, 0.09537, 0.08404, 0.07240, 0.05834, 0.05274, 0.03384
```
  (r=0.31699 for n=2 is the exact opposite-corner optimum; the larger n are lattice cut-outs, polished for
  n=100 (0.28661 > FCC 0.28571) and n=729.)  Packings are saved in `tools/artifacts/spheres/`.

## 83 - completely multiplicative +-1 sequence (reference R)
* Format: exactly n tokens, each `1` or `-1` (`+1` accepted); `f(1)=1` required; complete multiplicativity is
  verified through the smallest prime factor for every i<=n (`f(i)=f(spf)*f(i/spf)`), which is equivalent to
  `f(xy)=f(x)f(y)` for all products <= n.
* `R=7`: max |prefix sum| of the function with f(3)=-1, f(p)=+1 for p=1 (mod 3), f(p)=-1 for p=2 (mod 3)
  (the "mod 3" Borwein-Choi-Coons type function; with f(3)=+1 it would be 13).  A hill-climb over the signs of
  primes > 1000 could not improve it.  Score `60R/M` for `M>=R`, `60+ln(R/M)` above.

## 111 - XOR-distinct subset (reference R)
* Format: `m` then exactly `m` integers.  Valid iff elements distinct in [1,n], pairwise XORs of all
  C(m,2) pairs distinct, **and `m >= floor(sqrt(n/2))`** (largest k with 2k^2<=n).  The statement lists the
  size bound as part of the definition of a valid S ("Any valid S is accepted ... you only need m >= ..."),
  so a smaller set is invalid (0), not a low partial score.  (Early pigeonhole rejection when
  C(m,2) exceeds the number of available XOR values keeps the check O(m^2) <= 17M.)
* `R` = size of the reference set `{(x<<p) | (x^3 xor 1)}` in GF(2^p) x GF(2^p) (Sidon set of the APN function
  x^3, xor 1 to keep 0 out), p chosen to maximise `min(2^p, floor((n+1)/2^p))`; built and fully verified by
  `tools/gen111.cpp`.  R = 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2295 for tests 1..10.
  For test 2 (n=2^23) R equals the required minimum 2048.  Score `60m/R` below R, `60+ln(m/R)` above.

## 183 - maximum independent set (reference R)
* Format: exactly N tokens, each exactly `0` or `1`.  Duplicate edges / self loops are harmless (self loops
  ignored).  Invalid if some edge has both endpoints selected.
* `R` = best independent set found by `tools/mis_ils.cpp` (smallest-last greedy start + ARW-style iterated local
  search, 240 s per graph).  R = 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 for tests 1..10.
  The instances look like they contain a planted independent set (e.g. smallest-last greedy already finds 4200
  in tests 1-2 and the long ILS never improved on it), but R is a heuristic value, not a proven optimum.
  (A plain static-degree greedy only reaches ~1000-2450 on tests 1-4/8-10, so the choice of start matters.)
  Score `60K/R` up to R, `60+ln(K/R)` above; K=0 gives 0.

## 205 - bracket sequence transformation (no reference file)
* Format: `Q` (0<=Q<=3n), then `Q` pairs `op x`; op in 1..6, op 5 / op 6 each at most twice.
* The operations are simulated exactly on an implicit treap (O(log n) per op, ~0.1 s for 10^5 ops):
  * ops 1-4: `s[x]` must be `(` and the pattern is parsed uniquely from bracket matching (A, B, C are the
    balanced blocks determined by the matches); the result is always `((A)B)(C)`; a pattern that does not occur
    at `x` is invalid.  Implemented as one/two deletions and insertions of `(`.
  * op 5: insert `()` so that it starts at index x (0<=x<=current length); op 6: `s[x..x+1]` must be `()`.
* The final string must equal s2 exactly (length 2n).  Verified against an independent naive Python
  implementation of the statement's rewriting rules on ~1000 random operation sequences (all six ops covered,
  invalid/corrupted positions included): no disagreement.
* Score: Q=0 -> 100 (only valid if s1==s2); else `P_low=60*max(0,(3n-Q)/(1.1n))`; `P=P_low` if `Q>=1.9n`, else
  `min(100,60+ln(1.9n/Q))`.

## 207 - Efficient Sorting game (reference "B H")
* Format: `R` (0<=R<=M), `R` swaps `u v` with 0<=u,v<N, then the integer `V` as last token.  The game is simulated
  (Jerry's swap, then the contestant's swap, per round); the array must be sorted after R rounds.  `V` must
  equal `R * sum|u-v|` (64-bit, max ~7e16): a wrong declared `V` is invalid (see shared rules).
* `V=0` -> 100.  Else `P_low=60*max(0,(B-V)/(B-H))`, `P=P_low` if `V>=H`, else `min(100,60+ln(H/V))`.
  If a reference file were degenerate (`B<=H`) the code uses `B=2H`.
* `H` = best value found by `tools/gen207.cpp` (min rounds R0 by binary search, then a "fix the cheapest of
  several sampled mismatches" simulation, tried with 2 round-counts x 3 sample sizes x 2 skip policies):
  1.107e15, 1.109e15, 1.102e15.  `B` = the textbook solution (R0 rounds, always fix the smallest mismatched
  index): 2.698e15, 2.693e15, 2.706e15 (B/H ~ 2.4).  The statement does not say how B was obtained; this is my
  interpretation of "baseline".  Note that the score is almost insensitive to H and very sensitive to B.

## 229 - LIS after ten range additions (no reference file)
* Format: claimed length, then exactly 10 lines `l r d` (1<=l<=r<=n, |d|<=x).  Fewer or more lines invalid.
* The operations are applied with a difference array (values up to ~1.1e10, 64-bit), the strict LIS is computed
  in O(n log n), and the claimed first number **must equal it** (see shared rules).
* Score: `P_low=100*len/n` if `len<=0.6n`, else `min(100,60+ln(len/(0.6n)))`.

## 247 - A_i <- A_j-1, A_j <- A_i+1 (reference m_std)
* Answer `Yes`/`No` (exact case).  Feasibility rule used by the checker: sums equal is necessary; for N>=3 it is
  also sufficient (exhaustive BFS for N=3,4 on small values + ~80 random N=3..20 instances all solved by my
  solver); N=2: only `B==A` or `B==(A2-1,A1+1)`.  Correct `No` -> 100; `No` when feasible -> 0; `Yes` when
  infeasible -> 0 (cannot reach B anyway).  Tests 11-15 are the infeasible ones (unequal sums).
* `Yes` then `M` then M pairs `i j` with 1<=i<j<=N, applied literally; final must equal B.  M<=10^7 accepted.
* Score: `M=0` valid -> 100; `P_low=60*max(0,(2m_std-M)/m_std)`; `P=P_low` if `M>=m_std` else
  `min(100,60+ln(m_std/M))`; `m_std=0`: only the empty sequence scores.
* `m_std` = best count found by `tools/solve247.cpp`: a token model (a token moving right gains +1, moving left
  loses 1; exact per-token move counts by BFS, Hungarian assignment of tokens to target positions, greedy op
  choice with one-step lookahead, 24-64 seeds x {original, mirrored instance} per run, two runs).  Lower bound from the same model for
  comparison: test 1: 154 vs found 190, test 20: 743 vs 858, test 16: 60 vs 60.  The statement does not define
  m_std (it is not necessarily the optimum); my values are best-effort and probably tighter than a "textbook"
  reference, so mediocre but valid answers can score low (0 once M >= 2 m_std).
  m_std for tests 1..10,16..20: 190, 260, 305, 362, 344, 327, 221, 298, 306, 284, 60, 170, 7, 25, 858 (best of two
  independent solver runs; the op lists are in `tools/artifacts/op247/`).

---

## Known imperfections / things to keep in mind

* All ten problems have a working checker.  Checker logic that follows the statement literally (27, 229 apart from the
  claim rule, 83, 111, 205) is exact; the unavoidable guesses are in the **reference values**:
  * 42: five of the n<=100 side lengths (s(66), s(67), s(68), s(85), s(89)) are conservative estimates, the rest of
    the table is from the packing literature as I remember it.
  * 48, 183, 207, 247: reference values come from my own heuristic solvers (`tools/`), not from known optima; a
    contestant who is better than my reference earns more than 60 (capped by the `ln` rule), one who is worse earns
    the lower-band score.  For 183 the values look like planted-set sizes; for 48 and 247 they are probably not optimal.
  * 83: R=7 is the strongest function I could produce; a weaker stored comparison function would make the true
    scores higher than mine.
  * 111: R is the algebraic construction; if the original stored the bare minimum floor(sqrt(n/2)), minimal answers
    would score 60 there but about 42 here.
* Strict rules a more lenient hidden checker might not share: extra trailing tokens are invalid; claimed values
  (229, 207) must be exact; 111 treats `m < floor(sqrt(n/2))` as invalid; 247 needs exactly `Yes`/`No`.
* Every checker finishes in well under 0.5 s on the real inputs (largest: 207 and 83 at ~0.1 s); memory < 100 MB.
  Tested under AddressSanitizer/UBSan on valid outputs and with random binary garbage for all ten.
