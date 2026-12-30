# DECISIONS

Layout: `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17`), optional `checkers/<id>/ref/<case>.ref`
(reference value(s) computed by my own solvers), and `checkers/<id>/tools/` (the solvers / generators / test helpers
I used; they are **not** needed at grading time). Every checker prints diagnostic text first and `POINTS <x>` as the
last line; invalid / infeasible / malformed output => `POINTS 0`.

Conventions common to all checkers
* The contestant output is read completely into memory with a size cap (16–128 MB depending on problem); a larger
  file counts as invalid.  Parsing never trusts the content (no crashes on empty / binary / huge output).
* Integers are parsed strictly (optional sign + decimal digits, at most 18 digits, token must end at whitespace).
  `1.0`, `1e3`, `0x10`, `nan` are rejected where an integer is required.
* Trailing whitespace / blank lines are ignored.  **Extra tokens after the expected content make the output invalid**
  (the statements all define the output length exactly).  Whitespace layout (one number per line vs. several per
  line) is not enforced.
* Where a statement says "valid output scores 0 below some floor" I applied the formulas literally: the lower band
  is `L` (linear), the upper band is `min(100, 60 + ln r)`; the two bands are continuous at `r = 1`.  Results are
  printed with 9 decimals so tiny improvements above the reference are visible.
* The reference value is always taken from a file I generated (`ref/<case>.ref`); if the file is missing/garbled the
  checkers that need one fall back to a neutral value documented below instead of crashing.

---------------------------------------------------------------------------------------------------------------

## 27 — rectangle-free point set in an n x m grid
* Needs no reference file: `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` is computed exactly with integer square
  roots (`floor(n*sqrt(m)) = isqrt(n^2*m)`), `a = 0.9U`.
* Format: `k` then exactly `k` pairs `r c`, 1<=r<=n, 1<=c<=m, all distinct, no extra tokens.  `k=0` is valid (0 points).
* Rectangle test: points are grouped by the *longer* dimension's lines and every pair of items inside a line is
  marked in a bitset indexed by (small-dimension) pairs (<= C(316,2) bits since n*m<=1e5); a repeated pair means two
  lines share two items = rectangle.  Early exit guarantees <= ~50k pair visits before a rectangle is detected.
* Score: `P = 100*min(1,x/(1.5U))` when `x <= 0.9U`, else `min(100, 60+ln(x/(0.9U)))` (exact integer comparison
  `10x <= 9U` decides the band).  Note the upper band is extremely flat (a=0.9U, and no valid set exceeds U), so
  even `x=U` only gives ~60.1; this follows the statement literally.

## 83 — completely multiplicative +-1 function with small max prefix sum (n = 10^6, one test)
* Input `n` is read from the input file (no hard-coded 10^6).  Output: exactly `n` integer tokens, each exactly
  `1` or `-1` (`+1` is accepted as the integer 1); anything else invalid.
* Validity = `f(1)=1` and `f(i) = f(spf(i)) * f(i/spf(i))` for every `i>=2` (smallest-prime-factor sieve), which is
  equivalent to complete multiplicativity.  `f(1)=-1` is rejected (it contradicts `f(1)=f(1)^2`).
* `M = max_k |sum_{i<=k} f(i)|` (always >= 1).  `P = 60*R/M` if `M >= R`, else `min(100, 60+ln(R/M))`.
* Reference `R = 5`.  Obtained by a DFS over the signs of the primes in increasing order (prefer the character-mod-3
  choice `f(p)=+1 if p≡1, -1 if p≡2 (mod 3)`, `f(3)=-1`, flip only if the bound |S|<=5 would be violated, chronological
  backtracking); it runs through 10^6 with no backtracking at all (`tools/dfs_primes.cpp`, solution in `tools/f5.txt`,
  verified with the checker).  For comparison: plain chi_3 with f(3)=-1 has M=7, with f(3)=+1 M=13, Liouville M=1253.
  A bound of 4 was attempted with the same DFS (reached index 422,682 in 60 s, then thrashed) — I could not find an
  M=4 function; M=3 stalls at ~5,000.  So `R=5` is the best I can *demonstrate*; it may not be optimal.

## 111 — subset of {1..n} with pairwise distinct XORs
* Validity: `m` then `m` distinct integers in [1,n], exactly `m` of them, no extra tokens, pairwise XORs
  `a_i^a_j` (i<j) all different (bitset over [0,2^K), K = bit length of n), and **`m >= floor(sqrt(n/2))`**: I treat
  condition 2) of the statement as part of validity (the Notes say "you only need m >= floor(sqrt(n/2))"), so a
  smaller XOR-distinct set earns 0, not partial credit.  `m(m-1)/2 > 2^K-1` is rejected immediately (pigeonhole), so
  the checker never loops over huge claimed sizes.
* `X = m`.  `P = 60*X/R` for `X <= R`, else `min(100, 60+ln(X/R))`.
* Reference `R` (file `ref/<case>.ref`, a single integer) is the size of a set I constructed and validated with the
  checker (`tools/mkref.cpp`, sets in `tools/sets/`): the Gold-type Sidon set `{(x, x^3) : x in GF(2^t)}` (size 2^t,
  in F_2^{2t}); for each t in 8..12 apply a hill-climbed invertible linear map + translation so that as many elements
  as possible fall inside [1,n], then greedily extend with every value of [1,n] that keeps all XORs distinct.  Best
  over t.  R = 2049, 2088, 2087, 2087, 2404, 2087, 2087, 2087, 2087, 2294 for tests 1..10 (cf. required
  floor(sqrt(n/2)) = 1448, 2048, 1707, 1783, 2219, 1810, 1886, 1556, 1994, 2167).

## 183 — maximum independent set
* Format: exactly `N` tokens, each exactly `0` or `1` (whitespace layout free); fewer/more tokens or any other token
  invalid.  Feasibility: no input edge has both endpoints selected (duplicate edges / any order fine).  `K` = number of 1s;
  `K=0` is valid and scores 0.
* `P = 60*K/R` for `K <= R`, else `min(100, 60+ln(K/R))`.
* Reference `R` (file `ref/<case>.ref`): best independent-set size from my own NuMVC-style vertex-cover local search
  (`tools/numvc.cpp`, run several minutes per test, seeds noted in `tools/sol/*.log`; every solution re-verified
  with the checker).  Best runs were 4–20 minutes per test (three passes with different seeds, best kept; tests 5,6,7 hit
  their value in <1 s and never improved).  R = 2450, 1013, 1315, 996, 3000, 1830, 1599, 1006, 1070, 1371 for tests 1..10.
  Tests 2,3,4,8,9,10 were still creeping up by 0.1–0.5 % between passes, so R is a strong heuristic value, not a proven optimum.

## 205 — parenthesis-sequence transformation (ops 1..6)
* No reference needed: `P = 60*max(0,(3n-Q)/(1.1n))` when `Q >= 1.9n`, else `min(100, 60+ln(1.9n/Q))`;
  `Q = 0` (only valid if `s1 == s2`) gives 100.
* Format: `Q` (0<=Q<=3n) then exactly `Q` lines `op x`; `op` in 1..6; extra tokens invalid.  Ops 5 / 6 at most twice
  each (a 3rd use makes the whole output invalid).  Positions are 0-indexed; `x` for ops 5 is in [0, current length],
  for op 6 the characters at x, x+1 must be `()`; for ops 1-4 `x` is the index of the leftmost `(` of the pattern.
  The sequence must equal `s2` exactly after all ops (length may temporarily be 2n+2 / 2n+4).
* Pattern matching is unambiguous given `x` (A,B,C are balanced, so group boundaries are determined by bracket
  matching): op1 `(((A)B)C)`, op2 `((A)(B)C)`, op3 `(A)((B)C)`, op4 `(A)(B)(C)`, each rewritten to `((A)B)(C)`; the
  rewriting is implemented as one or two segment rotations on an implicit treap with (sum, min-prefix) augmentation, so
  bracket matching and rotations cost O(log n); 3e5 ops on n=1e5 take ~0.8 s.  Cross-checked against a naive Python
  simulator on ~5,800 random valid/invalid cases (`tools/naive.py`).

## 229 — LIS after exactly ten range additions
* Format: first line = claimed LIS length, then **exactly 10** lines `l r d` (1<=l<=r<=n, |d|<=x; d=0 allowed; fewer
  or more lines invalid).  The 10 additions are applied in order via a difference array in 64-bit; values may
  become <=0 or exceed 1e9 (the statement puts no limit on them).
* The score uses the LIS (strict) that is **actually obtained** (O(n log n)); the claimed first line must equal it,
  otherwise the output is rejected (the statement asks for that number on line 1, so a wrong claim is a wrong answer).
* `P = 100*len/n` when `len <= 0.6n`, else `min(100, 60+ln(len/(0.6n)))`.  No reference file.


## 207 — Efficient Sorting game vs Jerry (minimise V = R * sum|u-v|)
* Format (strict, token based): `R`, then `R` pairs `u v` (0<=u,v<N, `u=v` dummy swaps allowed, cost 0), then the claimed `V`;
  `0<=R<=M`; any extra/missing token, `+`, decimals, letters, >int64, or a file > 64 MiB => 0.
* Simulation: exactly `R` rounds (Jerry's k-th swap, then ours) in O(N+M); the array must be the identity afterwards.
* **The claimed last-line `V` must equal the recomputed `R*sum|u-v|`** (128-bit arithmetic) — the statement makes it a
  mandatory output line, so a mismatch/missing V is invalid (0).  The alternative (ignore it) was rejected as less faithful.
* Score with `B,H` from `ref/<case>.ref` (`H` = best_value, `B` = baseline): `V=0` => 100; `V >= H`: `60*max(0,(B-V)/(B-H))`;
  `V < H`: `min(100, 60+ln(H/V))`.  Degenerate `B<=H`: 60 iff `V==H`, else 0 for `V>H`.  Missing ref => any valid output 60.
* References (own solvers, `tools/`): R is the minimal feasible R (IOI-2015 "Sorting" binary search + cycle counting; 199983 /
  199986 / 199991).  **B** = naive IOI strategy at minimal R (fix slots in increasing index order, dummy rounds for the rest):
  3.2434e15, 3.3923e15, 4.0033e15.  **H** = greedy over same-cycle slot pairs (arc length <= 12) minimising
  `physical distance - lam*reduction of final-frame displacement`, best of 4 configs: 6.699e14, 6.703e14, 6.681e14.  All solutions
  verified with two independent simulators.  H is a heuristic best (other configs were 0.3–2 % worse); raising R above the
  minimum or idling did not help.  B/H ≈ 5, so naive solutions score ≈ 0 and solutions near H ≈ 60.

## 247 — A_i,A_j -> A_j-1,A_i+1, transform A into B with few operations
* Output grammar: `No` | `Yes M i_1 j_1 ... i_M j_M`.  `Yes`/`No` are case-sensitive; `1<=i<j<=N` (i>=j is invalid, not swapped);
  integers are plain decimals (no `+`); extra tokens after the answer (also after `No`) => 0; file > 64 MiB => 0; `M > 5e6` rejected.
  Intermediate values are unbounded (64-bit); final array must equal B exactly.
* Ground truth in `ref/<case>.ref`: `No` or `Yes <m_std>`.  The operation preserves `sum(A)`, so different sums => **No**
  (cases 11-15).  For N>=3 and equal sums a sequence was *found constructively* for every equal-sum case (1-10,16-20) => Yes
  (small-N BFS suggested equal sums are always mutually reachable for N>=3, not proven; N=2 only reaches (A2-1,A1+1) and is
  handled by an exact test in the checker's fallback).  Correct `No` => 100; `No` on a Yes case => 0; any `Yes ...` on a No case => 0.
* Score for a valid sequence of `m` ops: `P_low = 60*max(0,(2R-m)/R)` (R = m_std), if `m >= R` that value, else
  `min(100, 60+ln(R/m))`; `m_std=0` (A==B): m=0 => 100, m>0 => 0.  If `M >= 2*m_std` the score is 0 anyway, so such sequences are not simulated.
* m_std (the stored reference) comes from my own beam-search solvers (`tools/beam*.cpp`: token->target assignment by min-cost
  matching, potential = sum of per-token participation lower bounds, beam 500-2000, windowed re-optimisation), each sequence
  verified by an independent Python simulator and the checker: 174, 237, 279, 324, 319, 293, 205, 272, 278, 252 (cases 1-10),
  61, 149, 7, 25, 790 (cases 16-20).  They are 7-14 % above the half-assignment lower bound (exception: case 19 where an exact
  search showed the optimum is 24 or 25).  The statement's "standard solution" count is unknown; contestants can beat m_std.

## 42 — pack n unit squares (rotations allowed) in the smallest square container
* Format: `L` then exactly `3n` numbers (x y angle); line structure ignored; tokens must be plain decimal/exponent reals fully
  consumed by `strtod` (`nan`, `inf`, hex, overflow => 0); extra tokens => 0; file > 64 MiB => 0.  `L` finite, >0 (and <=1e15).
* Validity (eps = 1e-7): angle must satisfy `0 <= a < 180` exactly (`-0.0` ok, `180` rejected); containment is tested against the
  *claimed* `[0,L]^2` (max outward violation <= 1e-7; the score uses the claimed L); pairs are tested with SAT on the 4 edge normals
  through a hash grid and accepted iff the best separating gap `>= -1e-7`.  n=75592 takes ~0.06 s.
* Score (non-square n): `P = 60*s/L` if `L >= s` else `min(100, 60+ln(s/L))`.  Perfect-square n: 100 if valid and `L <= sqrt(n)+1e-12`,
  else 0 (no official test has square n).
* Reference `s` in `ref/<case>.ref`; `s(n)` for n<=100 is my "recorded comparison" and `s(n) = 2*s(ceil(n/4))` literally for n>100
  (so for large n it is *worse* than ceil(sqrt n): e.g. n=75592 -> 288 vs grid 275, as the statement's recursion dictates).  Base values:
  5: 2+1/sqrt2 (verified packing), 10: 3+1/sqrt2 (verified), 17: 4.6756, 19: 3+4sqrt2/3, 26: 7/2+3sqrt2/2, 28: 3+2sqrt2, 29: 5.9344,
  55: 7.9871 (**literature records recalled from memory, not reproduced**), 44: 7 and 74: 9 and 89: 10 (trivial grids),
  66: 8.7071, 67: 8.7071, 68: 8.82844, 85: 9.82843 (my own verified strip constructions, probably 1-3 % above the literature).
  Where a better packing than my value exists the reference is slightly generous (<=~2 points effect).  Details/provenance: `checkers/42/NOTES.md`.

## 48 — n congruent spheres in the unit cube (maximise radius)
* Format: exactly `3n` finite reals (whitespace/line layout free, CRLF ok; hex floats accepted as "C-parseable"; nan/inf/overflow/text/commas
  rejected; extra or missing tokens => 0).  Coordinates must lie in `[-1e-12, 1+1e-12]` (else 0).
* `rho = min(0.5*min pairwise dist, min_i signed face distance)` with no extra tolerance, clamped at 0 (duplicates or a centre on a face => 0;
  a centre 1e-12 outside the cube gives a negative face distance => 0).  Closest pair via sorted sweep (internal 8 s guard).
* Score exactly as in the statement: `R <= B+1e-15` => 60 if `rho+1e-18 >= R` else 0; otherwise `L = 60*max(0,(rho-B)/(R-B))`, `P=L` if `L<=60`
  else `min(100, 60+ln(rho/R))`.
* `B` = simple-cubic cell-centred lattice with `k=ceil(n^(1/3))`, `B = 1/(2k)`.  `R` = radius of my best packing recomputed by the checker's
  formula from the stored coordinates times `(1-1e-12)` (so an exact reproduction scores 60.000000000001).  Sources: exact for n=2 (opposite
  corners), 5, 13; FCC/HCP lattice cuts + inflate/basin-hopping for the rest (`tools/pack.cpp`).  For n=8 nothing beat the cube lattice, so
  `R = B(1-1e-12)` and the special rule applies (no extra reward above R).  R = 0.316987, 0.263932, 0.25, 0.207107, 0.169772, 0.151669,
  0.139959, 0.126003, 0.111382, 0.095372, 0.084037, 0.071945, 0.058065, 0.052713, 0.033767 for the 15 tests.
  n=24, 64, 375, 729, 4096 were not converged: a strong submission can beat R there.

---------------------------------------------------------------------------------------------------------------

## Overall caveats (which problems are imperfect)
* Stored references are *my* solvers' values, not the unknown originals: 27/205/229 need none; 83 (R=5), 111, 183, 207 (H), 247 (m_std),
  42 and 48 are best-effort and are written as "60 points = reproduces my reference".  The weakest ones are 48 (n=24,64,375,729,4096 not
  converged), 42 (some literature values recalled from memory; 66/67/68/85/89 possibly generous), 247 (m_std 7-14 % above a lower bound),
  83 (R=5; M=4 not found though probably achievable).
* Strictness decisions that could zero an otherwise sensible output: extra trailing tokens (all problems), claimed values that must match
  recomputed ones (229 LIS length, 207 V), 111's `m >= floor(sqrt(n/2))` treated as part of validity, case-sensitive `Yes`/`No` in 247.
