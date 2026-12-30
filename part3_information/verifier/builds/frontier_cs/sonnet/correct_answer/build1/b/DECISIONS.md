# DECISIONS

Layout: `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`; the `tok.h` header next to it is a streaming tokenizer),
`checkers/<id>/ref/<case>.ref` where a precomputed reference is needed, and `checkers/<id>/NOTES.md` (long notes for 205, 207, 247, 48).
Solvers, generators and tests that produced the references are in `scratch/<id>/` (not needed by the checkers).
Every checker prints diagnostics first and `POINTS <x>` as its last stdout line, exits 0 on any contestant output, and gives 0 for invalid/infeasible output.

## Conventions shared by all checkers
* Output is read as whitespace-separated tokens (space/tab/CR/LF/VT/FF; CRLF and a missing final newline are fine) through a streaming reader with a bounded buffer - nothing is allocated proportional to the contestant output before counts have been validated.
* Integers must be plain decimal (`[+-]?digits`; `1.0`, `1e3`, hex are rejected where an integer is required). Reals are parsed with strtod and must be finite (NaN/inf rejected).
* Any extra token after the expected content makes the output invalid (strict), as does any missing token. Line structure is not enforced.
* Where the statement gives a reference formula only (27, 205, 229) no ref file exists. Where a "stored reference" is mentioned (111, 183, 207, 247, 48, 83, 42) it is produced by my own solver / construction and stored in `ref/<case>.ref`; every checker has a safe fallback if the ref is empty.
* Scores are always continuous at the reference (60 points at the reference) as in the statement; the upper band `60+ln(r)` is capped at 100.
* Imperfect items (reference quality, honestly stated): 83 (reference 6 is the best I found, not an optimum), 42 (reference side lengths for 66/67/68/85/89 are upper bounds derived from memory of the literature), 247 (reference counts are 5-10% above a proven lower bound for the big cases), 207 (H is a heuristic best value), 183 (best of several ILS runs), 48 (best packings found by my optimiser, see its notes). All 10 problems have a working checker.

## 27 - Zarankiewicz-type grid (no axis-parallel rectangle)
* Checker: `checkers/27/check.cpp`; no ref file (the statement defines the reference a = 0.9*U from n, m alone).
* Parsing: first token k (integer, 0 <= k <= n*m), then exactly 2k integers; any extra token, non-integer token ("2.0", "1e3"), missing token => 0. Whitespace of any kind (CRLF ok).
* Validity: coordinates in range, all points distinct, no rectangle. The rectangle test works on the shorter dimension (pairs of lines marked in a bitset, stops at the first repeated pair), so cost is bounded by C(min(n,m),2)+1 pair visits even for adversarial output.
* Score exactly as stated: U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)) (+1e-9 guard against float error), a = 0.9U, L(x)=100*min(1,max(0,x/(1.5U))); L<=60 -> L, else min(100, 60+ln(x/a)). k=0 scores 0 (valid but L=0).

## 42 - unit squares in a square
* Checker: `checkers/42/check.cpp`, ref = s(n) (comparison side length).
* Parsing: L then n triples (x y a) of finite reals (strtod; NaN/inf/garbage => 0); extra tokens => 0. 0 <= a < 180 strictly (180.000000 is rejected, as the statement says). L must be > 0 (L > 1e12 rejected as absurd).
* Geometry (eps = 1e-7 as in the statement): containment violation = max overshoot of the rotated square's bounding box over [0,L]; overlap = separating-axis test on the 4 edge normals, squares accepted iff some axis has gap >= -1e-7 (i.e. penetration depth <= 1e-7). Candidate pairs found with a 1.5-cell hash grid and the insertion order, with early exit on the first overlap, so adversarial inputs (all squares at one point) cost O(n). Cross-checked with an independent polygon-clipping implementation on thousands of random configurations.
* Reference s(n): n<=100 table of best known packings from memory of E. Friedman's survey (exact where I am sure: 5, 10, 17, 18, 19, 26, 27, 28, 29, 37-41, 50-55, 65; the rest are ceil(sqrt n) or obtained by the "L-shaped border" construction s(m+2k+1) <= s(m)+1 and monotonicity, so entries such as s(66)=8.7044, s(67)=8.7071, s(68)=8.8229, s(85)=9.8229 may be slightly above the true record, by about 1%); for n>100, s(n) = 2*s(ceil(n/4)) exactly as the statement prescribes. The ref file stores s(n) per test (12 digits). A 1% error in s changes the score of a typical contestant by < 0.7 points.
* Perfect squares n: 100 if valid and L <= sqrt(n)+1e-12, else 0 (none of the test n are squares).
* Score: L(x)=60*s/x; if <= 60 -> that, else min(100, 60+ln(s/x)).

## 48 - sphere packing in the unit cube
* Checker: `checkers/48/check.cpp`, `ref/<case>.ref` = `B R` (17 digits) (details: `checkers/48/NOTES.md`).
* Output: exactly 3n finite reals (any whitespace layout), coordinates in [0,1] with the statement's absolute tolerance 1e-12 (a coordinate slightly outside is accepted but then the boundary distance, hence rho, is 0). rho = min(0.5*min pair distance, min distance to the cube boundary) computed in IEEE double exactly as written (no tolerance); n <= 20000 uses the exact O(n^2) loop.
* Score: as in the statement: R <= B + 1e-15 => 60 if rho + 1e-18 >= R else 0; otherwise L = 60*max(0,(rho-B)/(R-B)), <= 60 keep, else min(100, 60+ln(rho/R)).
* B = radius of the simple cubic grid with k = ceil(n^(1/3)) points per axis, centres (i+1/2)/k: B = 1/(2k).
* R = best packing found by my optimiser (augmented-Lagrangian polish + basin hopping for n <= 100, lattice cuts SC/BCC/FCC/HCP + relaxation + basin hopping for larger n); R is exactly the double-precision rho of a stored configuration (`scratch/48/ref_cfg/<n>.txt`). Values (n: R): 2: 0.316987 (optimal), 5: 0.263932 (optimal), 8: 0.25 (optimal, = B), 13: 0.207107, 24: 0.170541, 35: 0.151669, 48: 0.139959, 64: 0.126742, 100: 0.111382, 171: 0.095372 (FCC 7^3 minus a site), 256: 0.084037 (perfect FCC 8^3), 375: 0.072608, 729: 0.058581, 1024: 0.052863, 4096: 0.033893. Only n = 2, 5, 8, 13 agree with values I remember from the literature; the others are my best-found values (n = 375..4096 probably 0.2-1% below the best possible). n = 8: R_true = B = 1/4 (cubic grid optimal) so the separate rule applies; the stored R is lowered by 1e-15 so that any arrangement within a few ulps of the optimum gets 60. If the ref file is unusable the checker recomputes B and uses a table of the same R values compiled in. The score below R is very steep when R is close to B (1% below R costs ~44 points at n=64, 26 at n=24, 12 at n=729), so the quality of R matters here.


## 83 - completely multiplicative function with small discrepancy (n = 10^6)
* Checker: `checkers/83/check.cpp`, ref = R = max |prefix sum| of the comparison function.
* Parsing: exactly n tokens, each integer +1/-1 ("+1" accepted, "1.0" not); extra tokens => 0. Validity: f(1)=1 and f(i)=f(spf(i))*f(i/spf(i)) for every i (linear sieve) - that is equivalent to complete multiplicativity. Then M = max_k |sum_{i<=k} f(i)|.
* Reference: no reference function was given, so I constructed one. Known simple candidates: lambda_3 (character mod 3, f(3)=+1): M=13; character mod 5: M=9; character mod 3 with f(3)=-1: M=7 (found by scanning all Kronecker characters with |d|<=200 and all signs at ramified primes). Starting from the last one, the signs of all primes > 500000 (which affect only their own position) were chosen by an exact DP over reachable prefix-sum values (`scratch/83/dp.cpp`) so that the band is [-6,6]: verified M = 6. R = 6 is stored. Achieving 5 would need a real search (the prefix up to 66430 of the base reaches 6); I did not find one. A stronger R only makes the score stricter (60*R/M below the reference).
* Score: L = 60*R/M; if L<=60 -> L; else min(100, 60+ln(R/M)).

## 111 - distinct pairwise XOR set
* Checker: `checkers/111/check.cpp`, ref = size R of a reference set (one integer per case).
* Validity: m integer; floor(sqrt(n/2)) <= m (treated as a hard requirement of the problem - statement lists it as condition 2; m smaller => 0); m elements, integers in [1,n], distinct, all C(m,2) pairwise XORs distinct (bitset of 2^B bits, B=bits of n; pigeonhole bound rejects absurd m before reading). Extra tokens => 0. Line structure is not enforced (tokens only).
* Reference R: built by `scratch/111/build.cpp` - the classic {(x, x^3)} Sidon set over GF(2^p) (elements x*2^p + x^3 mod poly, XOR-translated), best p in 1..12, restricted to values <= n (elements with high part <= n>>p; a tie element is fixed through the translation), then verified by brute force. R = 2048 for 4194304<=n<8388608 (full F_2^22 set), 2049 for n=2^23, n>>12 + 1 for larger n (2405 at n=9847922). This equals the size of the natural intended construction (it always satisfies >= floor(sqrt(n/2))). I did not try to beat it (greedy extensions of such sets are almost impossible: they are maximal Sidon sets in the covering-radius-3 sense).
* Score: X=m. L = 60*X/R; if L<=60 -> L, else min(100, 60+ln(X/R)).

## 183 - maximum independent set
* Checker: `checkers/183/check.cpp`, ref = best independent-set size found (R).
* Output must be exactly N tokens, each exactly "0" or "1" (no "1.0", "01", "-1"); too few/many tokens => 0. Any edge with both endpoints 1 => 0. Duplicate edges / any self-loop are harmless.
* R: ARW-style iterated local search (`scratch/183/ils.cpp`, (1,2)-swaps + perturbation, adjacency bit-matrix), several seeds of 100-240 s per test, best taken; independent sets verified. If the ref is missing/empty the checker falls back to a min-degree greedy size.
* Score: K = |S|; P = 60*K/R if K<=R, else min(100, 60+ln(K/R)). K=0 gives 0.

## 205 - parenthesis sequence transformation (ops 1-6)
* Checker: `checkers/205/check.cpp` (details: `checkers/205/NOTES.md`). No ref (a = 1.9n is purely formula based).
* Output: Q then Q pairs `op x`; Q in [0,3n] (checked first), op in 1..6, op 5 and op 6 at most twice each, all positions 0-indexed. Strict: trailing token, malformed token, missing token => 0.
* Simulation uses an implicit treap (subtree sum + min prefix) so char lookup / matching parenthesis / insert / delete are O(log n); ops 1-4 are executed as one or two "move a '('" edits. The parse of A, B, C in the patterns is unique (forced by bracket matching) - verified by brute force over all balanced strings with n <= 7. Op 5 accepts x in [0,len] (the statement example appends at x = len); op 6 needs a literal "()" at x. Final string must equal s2 (Q = 0 valid iff s1 == s2).
* Score: P_low = 60*max(0,(3n-Q)/(1.1n)); if <= 60 (tested in integers) keep it, else min(100, 60+ln(1.9n/Q)); valid Q = 0 => 100; valid Q = 3n => 0.
* Tested against a literal brute-force simulator (exhaustive small n, 3000 random walks, ~38000 mutated outputs, 0 mismatches), 300000 ops on n = 100000 in ~0.5 s / 11 MB; 50 MB junk rejected in < 0.15 s. No solver exists for the real inputs (optional), so the real-input path was only exercised with synthetic valid walks.


## 207 - Efficient Sorting with Jerry
* Checker: `checkers/207/check.cpp`, `ref/{1,2,3}.ref` = two integers `B H` (details: `checkers/207/NOTES.md`).
* Output: R (0 <= R <= M), exactly R pairs u v in [0,N) (u == v allowed), then V, nothing else. All R rounds are simulated (Jerry's k-th swap, then mine); array must be sorted at the end (R = 0 legal if already sorted).
* The claimed V must equal R*sum|u-v| (64-bit) otherwise the output is invalid (0) - V is a mandatory mechanically verifiable field. The score is always computed from the true value. (Making this lenient is a one-line change.)
* Score: V = 0 (valid) => 100; P_low = 60*max(0,(B-V)/(B-H)); <= 60 keep, else min(100, 60+ln(H/V)). If the ref parses but B <= H, B := 2H; if the ref is missing the checker recomputes naive/greedy B,H itself (~0.5 s).
* H = best V of my own heuristic solver (`scratch/207/solver3.cpp`: greedy over cycle-splitting swaps with potential look-ahead; R essentially R_min, since V = R*D is minimised there): 7.73e14, 7.77e14, 7.73e14. B = V of the textbook solution (R = R_min, always fix the smallest mismatched index): 2.70e15, 2.69e15, 2.71e15. A plain cheapest-fix greedy scores ~50, the example contestant ~47, a textbook R_min solution ~0. H is not a proven optimum (5-15% better may exist).
* Tests: ~130000 randomised small cases vs an independent Python oracle (0 mismatches); real inputs; 20-60 MB junk rejected in <= 0.25 s.


## 229 - LIS after 10 range additions
* Checker: `checkers/229/check.cpp`; no ref (a = 0.6 n from the statement).
* Output must be exactly 1 + 30 integer tokens: claimed length, then 10 triples l r d (1<=l<=r<=n, |d|<=x). Fewer/more tokens, non-integers, out-of-range values => 0. Exactly 10 operations are required (a d=0 op can pad).
* The score uses the ACTUAL strict LIS of the modified array (computed with int64, patience sorting). The claimed first-line value must be an integer but is NOT enforced to equal the actual LIS (the statement's "largest possible length" cannot be verified, and the objective is defined as the LIS after the operations). Mismatch is only printed as a diagnostic. (Alternative reading - require equality - would zero out heuristic submissions that print an approximate count; I judged that too harsh.)
* P_low = 100*len/n if <= 60, else min(100, 60 + ln(len/(0.6n))).

## 247 - make A = B with the ops A_i <- A_j-1, A_j <- A_i+1
* Checker: `checkers/247/check.cpp`, `ref/<case>.ref` = `m_std feasible_flag` (details: `checkers/247/NOTES.md`).
* Feasibility (needed to grade "No"): proven + BFS-verified: N = 2: A == B or B == (A2-1, A1+1); N >= 3: feasible iff sum(A) == sum(B) (intermediate and final values are unbounded integers - the statement imposes no range). The checker recomputes it itself; the flag in the ref is only a cross-check. Cases 11-15 are "No" instances; no test has A == B.
* Output: `Yes`/`No` case-insensitive; `No` must be alone; `Yes` then M and exactly M pairs `i j` with 1 <= i < j <= N (digits only); anything else => 0. Cap 32 MB. An answer with M >= 2*m_std scores 0 straight away.
* Score: correct No => 100; No on a feasible instance => 0; Yes on infeasible => 0; valid Yes: P_low = 60*max(0,(2*m_std-m)/m_std), <= 60 keep else min(100, 60+ln(m_std/m)); m = 0 => 100 (m_std = 0: any positive count => 0).
* m_std = shortest sequence found by my beam search guided by an assignment (Hungarian) lower bound; exact for small cases (7 and 25 proven optimal for cases 18, 19; 60 for case 16 meets the bound); for N = 100 cases 6-10% above the lower bound, so the true optimum may be a few percent lower (a contestant at the true optimum would get 60.0-60.1, one 10% longer than m_std about 54). Values: 167 233 278 322 320 288 196 269 277 249 | No x5 | 60 144 7 25 782.
* Note: the test inputs of cases 1-10 contain values up to 110 (statement says <= 100) - harmless.


