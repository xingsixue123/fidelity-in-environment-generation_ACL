# Checker decisions

Layout: `checkers/<id>/check.cpp` (+ `common.h`, a shared helper header) and, where a stored value is needed,
`checkers/<id>/ref/<case>.ref`. Compile: `g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`.
Call: `check <input> <output> <ref>`. The last line is always `POINTS <x>` (the line before it is a one-line
human-readable reason / summary). Generation sources and scratch for the references are under `refgen/`.

## Conventions shared by all checkers

* **Parsing is token based**: any whitespace layout is accepted ("Output exactly N lines" or "second line" is
  not enforced line by line), but the **number of tokens must be exactly what the format needs**: missing tokens
  *and* trailing extra tokens make the output invalid (0 points).
* Integers must be plain decimal (`[+-]?digits`, must fit int64). `1.0`, `0x10`, `1e3` are rejected where an
  integer is required. Reals must match `[+-]?(d+[.d*]|.d+)([eE][+-]?d+)?` and be finite (`nan`, `inf`, hex floats
  are rejected).
* Output files are read whole with a 64 MB cap (larger = invalid). A missing/empty/garbage output file is 0 points;
  every failure path prints `INVALID: ...` and `POINTS 0`. Checked with empty file, missing file, 5 MB of random
  bytes, 300-digit numbers, millions of tokens: always exit 0 / `POINTS 0`, no crash, no hang.
* Where the statement has a "valid but zero-ish" corner (zero objective), it is handled as stated in the problem's
  own scoring section; points are clamped to [0, 100].
* Points use the statement's formula literally: `P = 60*ratio` below the reference, `P = min(100, 60+ln(r))` above it.
  Notice that with this formula 100 points is unreachable in practice (needs r = e^40).
* Reference values are *my own* (the statement only says "stored"); how each was obtained is listed per problem.
  Where a stored value is missing/unparsable the checker falls back to a weaker built-in reference (listed below),
  which is never used for the official tests.

---

## 111 — Distinct pairwise XOR set (n up to 1e7)

* Validity: `m` integer, exactly `m` further integers, each in `[1,n]`, pairwise distinct, all `a_i xor a_j`
  distinct (checked with a 2^24-bit set; early exit on the first repeat, `m > 1e6` or `m(m-1)/2 > 2^bits-1`
  is rejected at once by pigeonhole).
* **The size condition `m >= floor(sqrt(n/2))` is treated as part of validity** (the statement lists it as condition 2
  and "Notes: you only need m >= floor(sqrt(n/2))"): a smaller set is 0 points, not partial credit.
* Reference `R` (`ref/<case>.ref`, a single integer): size of the algebraic Sidon-set construction
  `{ (a << d) | (a^3 xor 1) : 0 <= a < A }` over GF(2^d) (`x -> x^3` is APN, so XORs are distinct), with
  `A = min(2^d, floor((n+1)/2^d))`, best `d` per `n`. This gives 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294
  for the 10 tests (R >= floor(sqrt(n/2)) always). Every reference set was regenerated (`refgen/111/gen.py`) and passes
  the checker itself (full pairwise check). It is a *strong* reference (about sqrt(n) .. 1.4*sqrt(n/2)), so a solution that
  only meets the minimal `floor(sqrt(n/2))` bound scores roughly 42 (n near 2^22) to 55 points.
  Fallback if the ref is unreadable: the same formula computed inside the checker.
* Score: `L = 60*X/R`; if `L <= 60` then `L` else `min(100, 60+ln(X/R))`.

## 183 — Maximum independent set

* Output: exactly N tokens, each exactly `0` or `1`; an edge with both ends 1 is invalid (duplicate edges are harmless);
  `K = 0` scores 0.
* Reference `R` = a single integer = independent-set size. **All 10 graphs contain a planted independent set**
  (sizes 0.42*n for tests 1–4, 8–10; 3000/1830/1599 for the dense hub graphs 5–7). A plain iterated local search (ARW
  style) only found 2451/997/.../996 on tests 1, 2, 4, 8 (the planted set is invisible to degrees), but a spectral seed
  (eigenvector of the most negative adjacency eigenvalue, then greedy) recovers it immediately; ILS started from that seed
  (120 s each) did not improve it. `R` = 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
  Sources: `refgen/183/{ils.cpp,specseed.cpp}`. Every reference solution is re-validated with the checker.
  Caveat: R is "best found", not proven optimal.
  Fallback if the ref is unreadable: greedy minimum-degree independent set computed inside the checker.
* Score: `P_low = 60K/R`; if `<= 60` that, else `min(100, 60+ln(K/R))`.

## 205 — Parenthesis sequence transformation

* No reference file is needed: the score only depends on `n` and the operation count `Q`.
* Simulation: the sequence lives in an implicit treap with (sum, min-prefix) aggregates, so bracket matching is
  O(log n) and 3n = 300 000 operations on 2n = 200 000 characters take about 1 s.
* Operation semantics (all four patterns have the unique parse given by bracket matching; `x` is the index of the pattern's
  leftmost `(`; each op is applied only if the pattern actually occurs at `x`):
  1. `(((A)B)C)`  -> `((A)B)(C)` (needs `(((` at x),
  2. `((A)(B)C)`  -> `((A)B)(C)` (needs `((`, and a `(` right after the first block),
  3. `(A)((B)C)`  -> `((A)B)(C)` (needs a `((` right after the first block),
  4. `(A)(B)(C)`  -> `((A)B)(C)` (needs a `(` right after each of the first two blocks).
  5. insert `()` at `x` (0 <= x <= len), 6. remove `()` at `x` (needs `()` there). Ops 5/6 at most 2 times each.
  Verified against an independent naive (string-slicing) implementation on 1500 random valid/invalid sequences (0 mismatches),
  plus the statement's sample.
* Invalid: `Q` not an integer, `Q > 3n` or negative, bad op number, pattern mismatch, out-of-range `x`, >2 uses of op 5/6,
  extra tokens, final string != `s2`.
* Score: `Q = 0` -> 100; `P_low = 60*max(0,(3n-Q)/(1.1n))`; if `<= 60` that, else `min(100, 60+ln(1.9n/Q))`.

## 207 — Efficient Sorting (Jerry game)

* Output: `R`, then exactly `R` lines `u v` (0-indexed, in `[0,N)`), then the line `V`; no extra tokens. Rule `0 <= R <= M`.
  The game is simulated literally (Jerry swap k, then ours, for k < R; no early stop even if already sorted). The array must be sorted after round R
  (R = 0 requires an initially sorted array).
* **The final `V` line must equal `R * sum|u-v|` exactly** (otherwise the output is invalid, 0). `V` is computed by the checker (128-bit product, must fit int64).
* Reference file `ref/<case>.ref` = `B H` (two int64). The statement says they are "read from the answer file" but does not define them, so:
  * `B` (baseline) = V of the plain IOI-2015-Sorting solution: smallest feasible R (binary search on `c(R) = N - cycles(P_R) <= R`, monotone),
    then cycle-by-cycle decomposition `swap F[i], F[F[i]]` with no attention to distances, spare rounds = dummy `(0,0)` swaps.
    B = 3243379531304430, 3392344246279110, 4003286923581418.
  * `H` (the 60-point target, `best_value`) = best V my own solver found: 356084271000000, 353956492200000, 359874714000000. Finding: V falls when R grows even though
    `V = R*D` (more rounds = more chances to fix an element cheaply), so the best solutions use `R = M = 600000`, D ~ 5.9e8. The solver is "fix a cycle edge when it is
    short, otherwise prepare a future short edge using the next 6 Jerry swaps, and use spare rounds to bring the remaining elements close"; the agent's own estimate is that it
    is a decent but not near-optimal target (last 40k elements cost ~40 % of D). For orientation: the min-R "closest same-cycle pair" greedy gives V ~ 1.07e15 (score ~45),
    the baseline scores 0.
  * Sources `refgen/207/` (`solver3.cpp`, `base.cpp`, `greedy.cpp`, `verify.cpp`); every reference output was re-validated by the checker (`out/<case>.out`, `out/<case>.base.out`).
  * Guard: if `B <= H` (never the case here) the checker gives `min(100, 60+ln(H/V))` for `V <= H`, else 0. If the ref is unreadable and `V > 0` the output gets 0 (no fallback possible).
* Score: `V = 0` -> 100 (also if R > 0 but all swaps are dummies and Jerry sorts the array). Otherwise `P_low = 60*max(0,(B-V)/(B-H))`; if `<= 60` that, else `min(100, 60+ln(H/V))`.

## 229 — LIS after 10 range additions

* No reference file needed (`a = 0.6 n`).
* Output must be: first line integer `len`, then **exactly 10** lines `l r d` (statement: "The output should contain 11 lines";
  fewer operations are not accepted; use `d = 0` for unused ones). `1 <= l <= r <= n`, `|d| <= x`.
* The checker applies the ops (64-bit, values may leave `[1,1e9]`; the statement puts no limit on temperatures) and computes the
  **actual strict LIS**. **The claimed first-line number must equal the actual LIS**, otherwise the output is invalid (0).
  (Alternative would have been to ignore or lower-bound the claim; I chose strict equality because the first line is part of the
  specified output.)
* Score: `P_low = 100*len/n`; if `<= 60` that, else `min(100, 60+ln(len/(0.6 n)))`. Differential test vs Python (1500 random cases): 0 mismatches.

## 247 — A_i <- A_j-1, A_j <- A_i+1

* Output: `Yes`/`No` (**exact case**), for `Yes`: `M` then exactly `M` lines `i j` with `1 <= i < j <= N`. Intermediate values are
  unconstrained (the statement only restricts the input).
* Feasibility rule used by the checker (proved, and brute-force checked by BFS for N=3,4): with `E_k = A_k - k` the op is
  `(E_i,E_j) -> (E_j+g, E_i-g)`, `g=j-i-1`; for `N>=3` the generated group contains all permutations and all zero-sum integer translations,
  so the target is reachable **iff sum(A)=sum(B)**; for `N=2` iff `A=B` or `B=(A_2-1,A_1+1)`. The 15 feasible / 5 infeasible tests
  agree with this (tests 11–15 have unequal sums). Correct `No` = 100; `No` on a feasible instance = 0; `Yes` on an infeasible one = 0.
* Reference `m_std` (`ref/<case>.ref`: integer, or `-1` = infeasible) = best operation count found by my own solver
  (beam search guided by a min-cost-assignment lower bound, exact IDA* for tiny N; sources `refgen/247/`). It is **not** the optimum on
  most N=100 cases (the solver's own lower bounds are 4–9 % below on cases 1–10, 17, 20; cases 16, 18, 19 are proven optimal):
  167, 230, 273, 319, 313, 287, 194, 266, 272, 247, -1 x5, 60, 142, 7, 25, 772.
  Every reference output is re-validated by the checker.
  Fallback if the ref is unreadable: `m_std = 2N` (not used officially).
* Score: `m_std = 0` (A=B): 0 ops -> 100, any positive count -> 0. Otherwise `P_low = 60*max(0,(2 m_std - m)/m_std)`, and if `<= 60` that
  else `min(100, 60+ln(m_std/m))`.

## 27 — Rectangle-free point set in an n x m grid

* No reference file (`U`, `a = 0.9U` are closed-form from n, m).
* Validity: `k` integer in `[0, n*m]`, exactly k distinct in-range points; rectangle test: two rows may share at most one column
  (pairs over the smaller dimension are marked in a bitset, so the work is bounded by O(min(n,m)^2); the statement's "four distinct
  pairs" is exactly this). Differential test vs brute force (800 random grids): 0 mismatches.
* Score as stated: `L = 100*min(1,max(0,x/(1.5U)))`; `P = L` if `L <= 60`, else `min(100, 60+ln(x/(0.9U)))`.
  Observation (not a decision): because the true maximum is `<= U`, the best conceivable score is `60+ln(1/0.9) ~ 60.1`
  (a projective-plane solution for 316x316 gets 60.03).

## 42 — Unit squares in a square container

* Validity as in the statement with epsilon 1e-7: containment against the claimed `L` (a rotated square is inside iff its bounding box
  `x +- 0.5(|cos|+|sin|)` is within `[0,L]` up to 1e-7), and for each pair the SAT separation (max over the 4 edge-normals of
  `|a.d| - r1 - r2`, r = projected half extent) must be `>= -1e-7` (= penetration depth <= 1e-7). Candidate pairs come from a spatial hash
  (cell 1.5); a cell with more than 9 centres is rejected (area argument), so the check is near-linear even for adversarial input.
  Angle must satisfy `0 <= a < 180` strictly (so `180` is invalid; `-0.0` is fine). `L` must be finite, `0 < L <= 1e9`.
  Exactly `1 + 3n` tokens. I did **not** loosen the 1e-7 tolerance: a contestant printing only 6 decimals can fail on tightly touching
  squares — that is what the statement says. Differential test against an independent polygon-clipping/distance computation (2800 random pairs): 0 mismatches;
  touching/overlap-by-1e-6/by-5e-8 cases behave as expected.
* Perfect-square `n`: 100 if `L <= sqrt(n)+1e-12`, else 0 (valid output assumed). (No official test has a square n.)
* Non-square `n`: `s(n)` from `ref/<case>.ref` (real). `s(n)` for `n <= 100` is the *recorded comparison*; I do not have the hidden table, so I used:
  closed forms / best known where I verified an actual packing with my own checker (n=5: 2+1/sqrt2; 10: 3+1/sqrt2; 17: 4.675554;
  19: 3+4sqrt2/3; 26: (7+3sqrt2)/2; 28: 3+2sqrt2; 66: 8.707107; 67: 8.707107; 68: 8.828257; 85: 9.828433 — all packings are in `refgen/42/pack_*.txt`
  and pass `check`), plain grid `ceil(sqrt n)` for 44, 74, 89 (no better packing found), and the **literature values (recalled from memory, not reproduced)
  5.9345 for n=29 and 7.9872 for n=55** (slightly rounded up from 5.9344/7.9871). For `n > 100`: `s(n) = 2*s(ceil(n/4))` recursively, exactly as stated, so
  e.g. n=1780 -> 8*s(28)=46.627, **larger** than `ceil(sqrt n)=43`: a plain grid then scores slightly above 60 (60.05–60.1) for large n.
  Per-test values are in the `ref` files (20 numbers).
  Fallback if the ref is unreadable: `ceil(sqrt n)`.
* Score for non-square n: `L(x)=60*s/x`; `P = L` if `<= 60`, else `min(100, 60+ln(s/x))`.

## 48 — Sphere packing in a cube

* Output: exactly `3n` finite reals (any parseable real format), each in `[-1e-12, 1+1e-12]` (the statement's absolute tolerance); fewer/more tokens, `nan`, `inf`,
  out-of-range = invalid. The checker computes `rho = min(0.5*min pair distance, min distance to a face)` in double precision (pair scan sorted on x, O(n^2) worst case, n <= 4096 officially);
  a coordinate in `[-1e-12,0)` gives a negative `rho` which scores 0. Duplicated centres -> `rho = 0` -> 0 points.
* Reference file `ref/<case>.ref` = `B R` (17 significant digits):
  * `B` = simple cubic lattice radius `1/(2k)`, `k = ceil(n^(1/3))` (the statement says "baseline and comparison radii stored with the test" without defining them).
  * `R` = best radius found by my own search (multistart + basin hopping for n <= 100, exact FCC magic numbers for n = 171, 256, FCC/HCP lattice scans with vacancy/insertion polish
    + basin hopping for n >= 375), always recomputed from the saved coordinates (`refgen/48/best/<case>.txt`, two independent verifiers + this checker agree):
    n = 2, 5, 8, 13, 24, 35, 48, 64, 100, 171, 256, 375, 729, 1024, 4096 -> R = 0.316987, 0.263932, 0.25, 0.207107, 0.170541, 0.151669, 0.139959, 0.126743, 0.111382, 0.095372,
    0.084037, 0.072730, 0.058778, 0.052893, 0.033788 (B = 0.25, 0.25, 0.25, 1/6, 1/6, 1/8, 1/8, 1/8, 0.1, 1/12, 1/14, 1/16, 1/18, 1/22, 1/32).
  * Honest caveat: no table of best-known values was available. the search agent reports that n = 2 (two opposite corners), 8 (cube corners) and 13 match closed forms and that n = 24, 35, 48, 100 were reproduced by independent seeds / the lattice route (I did not re-derive them); n >= 375 are probably
    0.1–a few % below the best known packings (n = 4096 got no basin hopping). A 1 % error in R changes a score by ~0.01 point on the log branch, but more on the linear branch
    (`60*(x-B)/(R-B)`), where a too-large R lowers scores.
  * **n = 8**: `R = B = 0.25` (cube corners, my search found nothing better), so the statement's separate rule applies: 60 if `rho + 1e-18 >= R`, else 0 (no bonus above 60).
  Fallback if the ref is unreadable: `B = R = 1/(2k)` (separate rule).
* Score: `L = 60*max(0,(rho-B)/(R-B))`; `P = L` if `L <= 60`, else `min(100, 60+ln(rho/R))`.

## 83 — Completely multiplicative +-1 function

* Output: exactly n tokens `1`/`-1` (`+1` accepted), `f(1)=1`, and `f(i) = f(spf(i)) f(i/spf(i))` for all i (linear sieve; this is equivalent to
  `f(xy)=f(x)f(y)` for all `xy <= n`). Any violation = 0.
* Reference `R` (`ref/1.ref`) = **5**: a function found by DFS over primes (Kronecker character of D=-3 as value ordering, `f(3)=-1`, prefix bound 5, backtracking),
  validated with the checker (`M=5`, first reached at k=7381). For comparison the Borwein-Choi-Coons function (p/3, f(3)=+1) has `M=13` and scores 60*5/13 = 23.
  The reference is deliberately the best found, not a "textbook" function; a stronger search might reach 4. Source: `refgen/83/`.
  Fallback if the ref is unreadable: M of the Borwein-Choi-Coons function computed in the checker.
* Score: `L = 60R/M`; if `<= 60` that else `min(100, 60+ln(R/M))`.

---

## Overall status

All 10 problems have a checker and (where needed) references; none was left as a stub.
Weakest points (scores are still sensible, but the 60-point level is my own estimate rather than the original one):
* **42**: `s(n)` for `n <= 100` is partly reconstructed (see above; 29 and 55 are literature values from memory); for `n > 100` it follows the stated recursion, which is *worse* than a plain grid for most tests.
* **207, 247, 48, 183**: references are the best values *I* found (not proven optimal). 183's reference is the planted independent set (probably what an original generator would store).
* **83**: R = 5 is a strong reference (the Borwein-Choi-Coons function gets 13), the true optimum may be 4 or lower.
* **111, 247, 229, 207**: strict-format decisions (size bound counted as validity; exact `Yes`/`No` case; claimed LIS / claimed `V` must be correct) — any of these could be relaxed by changing a single line.

Reproduction: `refgen/regress.sh` recompiles every checker and runs it on every test with the stored reference solutions (all give 60 points — 100 for the five 247 `No` cases — except
the plain-grid check for 42, which prints the grid's score). Inputs are read from `$IN` (default: the given problems directory).
