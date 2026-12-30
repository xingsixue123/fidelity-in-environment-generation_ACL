# Checker decisions (10 problems)

Layout: `checkers/<id>/check.cpp` (C++17) or `check.py` (247), reference files in `checkers/<id>/ref/<case>.ref`.
Helper code that is **not** part of the deliverable but documents how references were made: `tools/`
(`regress.py` re-runs every checker against the owner's graded examples; `tools/solutions/` holds the solutions I built).

## Conventions used by all checkers
* Output is read as whitespace-separated tokens (CR/LF/tabs are fine). The number of tokens must match the format exactly;
  **trailing extra tokens make the output invalid** (the owner's grades require this: e.g. 247 ex2/ex3 print `No` plus an extra token and
  get 0; 83 ex2/ex3 print extra values and get 0). Integers are plain `[+-]digits` (no `1.0`, no hex); reals are parsed with `strtod` and must be finite.
* Any invalid / infeasible / unparsable / empty / missing output gives `POINTS 0`. Output files are read with a size cap, no checker allocates more than ~100 MB or runs more than a few seconds
  (205 with 300 000 operations at n=100000: ~1.3 s). I fed every checker empty, binary, 20 MB-digit, 3 M-line, `nan`, huge-integer and missing files: all exit 0 with `POINTS 0`.
* The statements say the checker "reports P/100"; the task asks for points, so the last line is `POINTS P` with P in [0,100]
  (printed with 6 or 9 decimals; the owner's values are rounded to 6 decimals).
* Score formulas are implemented literally from each Scoring section (lower band `L`, then `min(100, 60+ln r)` above the reference).
* Evidence: `python3 tools/regress.py` compares my points with the owner's `grade.json` for all 3 examples x all cases (318 case scores):
  max difference 5e-7 (rounding), problem scores identical. Note that for some problems the reference value had to be *recovered from the owner's
  grades* (marked **[from ex1]**); agreement there is by construction, not independent confirmation.

## 111 Distinct Pairwise XOR Set
* Valid iff: first token m, exactly m further integers, all in [1,n], distinct, m >= floor(sqrt(n/2)) (I treat the statement's condition 2 as part of validity),
  all pairwise XORs distinct (bitmap over 2^24; m > 6000 is rejected immediately since at most 2^24-1 non-zero XOR values exist).
* Reference R: ex1 gives R = 2048 (n<=2^23), 2404 (n=9847922), 2294 (n=9396918). This is exactly `R(n)=max_k min(2^k, floor(n/2^k))`, i.e. the size of the algebraic
  set {(a<<k) | a^3 in GF(2^k), a < n>>k} (xor-translated by 1 to avoid 0), k=11 or 12. **[from ex1, then explained]** I built these sets
  (`tools/gen111.py`), verified them with the checker (all 10 tests reach R exactly) and store R in `ref/<case>.ref`. If the ref is empty the checker recomputes the formula.
* P = 60*X/R if X<=R else min(100, 60+ln(X/R)). ex2 (header 2049 but 2048 elements) and ex3 (element out of range) are invalid -> 0, as in the owner's grades.

## 183 Maximum Independent Set
* Exactly N tokens, each `0` or `1` (ex2/ex3 print a single non-0/1 token -> 0). Independence checked over all edges (multi-edges harmless).
* Reference R = stored reference size. **[from ex1]**: ex1 gets exactly 60 on cases 2-10, so R = its set size there (4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512);
  case 1 (ex1 got 56.257143 with K=3938) gives R = 4200. These look like planted independent-set sizes. I did not independently find sets of those sizes
  (a greedy min-degree baseline only finds ~2300 on case 1, so the planted structure is far from random). Fallback if ref is empty: greedy min-degree size (weak).
* P_low = 60K/R; if <=60 that, else min(100, 60+ln(K/R)).

## 205 Sequence Transformation
* Parse: `Q` then Q lines `op x` (exactly 1+2Q tokens), 0<=Q<=3n, op 5 / op 6 at most twice each.
* Simulation (implicit treap with bracket-matching queries, O(log n) per op). Pattern matching is purely structural: op at x requires s[x]='(' and the nested block structure of the
  pattern (A,B,C balanced, possibly empty; parse is unique). Rewrites: op1 `(((A)B)C)->((A)B)(C)`, op2 `((A)(B)C)->((A)B)(C)`, op3 `(A)((B)C)->((A)B)(C)`, op4 `(A)(B)(C)->((A)B)(C)`.
  Op 5 inserts `()` so that it starts at index x (0<=x<=len); op 6 removes the `()` that starts at x (must be `()`). This reading reproduces the statement's example (ops 5 6 / 4 0 / 6 6).
  I cross-checked the treap against an independent brute-force implementation that enumerates (A,B,C) decompositions (thousands of random small cases, all four ops, `tools/diff205.py`).
* Valid iff the final string equals s2. Q=0 valid only if s1==s2 (then 100). P_low = 60*max(0,(3n-Q)/(1.1n)); above 60 (Q<1.9n): min(100, 60+ln(1.9n/Q)). No reference file needed (a=1.9n).
* No owner evidence beyond zeros (all three examples are wrong answers), so the op semantics are my reading of the statement.

## 207 Efficient Sorting  **(imperfect: B and H are not recoverable)**
* Valid iff the output is exactly: R, R lines `u v` (0<=u,v<N), then one line V; 0<=R<=M; simulation (Jerry swap k, then my swap k) leaves the identity; the printed V must equal R*sum|u-v| (I require the claim to be right).
  ex2/ex3 (R=600000) do not sort the array under this semantics -> 0, matching the owner; ex1 is valid.
* Score: V=0 -> 100; P_low = 60*max(0,(B-V)/(B-H)); if P_low>60 (V<H): min(100, 60+ln(H/V)). Reference file: `B H`.
* The answer file of the owner is unknown. H ("best_value") = my best constructed solution (`tools/sol207.cpp`, greedy: at each round swap two positions at distance <=16 that lie in the same cycle of the
  remaining permutation, otherwise the best of 3000 "fix" swaps; R = minimal R found by binary search; best of 4 seeds): V = 1.0976e15, 1.0979e15, 1.0925e15.
  I found that ex1 is exactly the textbook algorithm (minimal R, `for i: while G[i]!=i: swap(i,G[i])`), V = 3.243e15, 3.392e15, 4.003e15.
* B: ex1 scores 1.032592 on case 1 and 0 on cases 2,3. One equation cannot fix both B and H, so with my H the baseline of case 1 is **calibrated** so that ex1 gets exactly 1.032592
  (B1 = 3.28095e15, ~1.2% above the textbook value); for cases 2 and 3 B is set to the textbook value (so ex1 gets exactly 0 as in the owner's grades). A different H changes scores of better solutions.

## 229 LIS after ten range additions
* Exactly 31 integers: claimed length then 10 triples `l r d` with 1<=l<=r<=n and |d|<=x. The claimed length must equal the true strict LIS of the modified array (a wrong claim -> 0).
  Fewer than 10 operations is invalid (the statement says 11 lines; `d=0` operations may pad).
* P_low = 100*len/n; above 60 (len>0.6n): min(100, 60+ln(len/(0.6n))). Reproduces ex1 exactly (e.g. 60.510819 for len=149997, n=149998). No reference file.

## 247 Replace A_i by A_j-1, A_j by A_i+1  **(imperfect: m_std is my own)**
* Output `No`, or `Yes`, M, then M lines `i j` with 1<=i<j<=N; simulated exactly. `No` must be the whole output (extra tokens -> 0, as the owner does for ex2/ex3).
* Feasibility: with N>=3 the goal is achievable iff sum(A)==sum(B) (verified by brute force BFS for N=3,4 and by the 5 tests where ex1's `No` scores 100: cases 11-15 are exactly the sum-mismatch tests).
  A correct `No` gives 100; `No` on a feasible case, `Yes` on an infeasible case give 0.
* Ref file: `No` for the infeasible cases (11-15); otherwise m_std. **m_std is not in the examples** (ex1 always prints `No`, ex2/ex3 are invalid), so it is my own best construction
  (`tools/sol247.py`: min-cost token assignment, greedy "+1 left / -1 right" swaps that also split permutation cycles, then a pivot-chain pure permutation phase; best of 300 randomised runs):
  249, 322, 360, 414, 406, 378, 267, 353, 363, 339 (cases 1-10), 90, 201, 9, 43, 883 (cases 16-20). The sequences are in `tools/solutions/`. They are probably not optimal (optimum for a pure permutation
  with k transpositions is k+2 by BFS, I only reach ~displaced+cycles); if the owner's m_std is larger, my scale is stricter than theirs.
* P_low = 60*max(0,(2m_std-M)/m_std); above 60 (M<m_std): min(100, 60+ln(m_std/M)); M=0 with A==B gives 100; if m_std=0 any positive M scores 0.

## 27 No-rectangle grid
* Exactly 1+2k tokens, 0<=k<=n*m, coordinates in range, points distinct; rectangle test = some pair of lines in the smaller dimension shared by two columns (bitmap of C(min(n,m),2) pairs, early exit), so it is fast even for 1x100000.
* U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)), a=0.9U, L(x)=100*min(1,max(0,x/(1.5U))); P = L if L<=60 else min(100, 60+ln(x/a)). Reproduces ex1 exactly. No reference file.

## 42 Unit squares in a square
* Tokens: L then 3n reals (x y angle). Angle must satisfy 0<=a<180 strictly. L must be >0 (and <=1e9, else 0). Containment: every corner within [-1e-7, L+1e-7].
  Overlap: separating-axis test; two squares are rejected only if their penetration depth exceeds 1e-7 (signed distance < -1e-7); broad phase on a hash grid, early exit.
* Reference s(n) **[from ex1]**: ex1 is the ceil(sqrt(n)) grid; solving its points gives the stored comparison sides. They coincide with s(n) = Friedman-table value for n<=100 (closed forms such as 3+2sqrt2 for n=28,
  3+4sqrt2 for n=66, (15+sqrt7)/2 for n=68, 8+1/sqrt2 for n=67, 5+7sqrt2/2 for n=89, 3+4sqrt2/3 for n=19, 11/2+3sqrt2 for n=85, 4-decimal values 2.7072/4.6756/5.9344/7.9871 for 5/17/29/55) and s(n)=2*s(ceil(n/4)) above 100.
  Stored in `ref/<case>.ref`; all 20 reproduce the owner's points to 6 decimals.
* Square n: 100 if L<=sqrt(n)+1e-12 else 0 (none of the 20 tests is a perfect square). Otherwise L(x)=60*s/L; <=60 that, else min(100, 60+ln(s/L)). The score uses the claimed L (after containment is verified).

## 48 Spheres in the cube
* Exactly 3n finite reals, each in [-1e-12, 1+1e-12]; radius = min(half min pair distance, min wall distance) (a coordinate slightly <0 gives a non-positive radius). Duplicate centres -> radius 0 -> 0 points.
* B and R **[from ex1, then explained]**: ex2 (the cubic lattice) has radius exactly 1/(2*ceil(n^(1/3))) and scores 0, so B = that simple-cubic radius; solving ex1's 8 non-zero scores gives
  R = (1/(4*sqrt2*n))^(1/3) (the FCC density bound) for every test, reproducing all 15 owner values to 6 decimals. `ref/<case>.ref` holds `B R`.
* L(x)=60*max(0,(rho-B)/(R-B)); <=60 that, else min(100, 60+ln(rho/R)); the R<=B+1e-15 branch is implemented (never triggered).
  Pair distances by a sweep over x-sorted points (worst case O(n^2)=1.7e7 at n=4096).

## 83 Completely multiplicative function
* Exactly n tokens, each exactly `1` or `-1`; f(1)=1 and f(i)=f(spf(i))*f(i/spf(i)) for every composite i (spf sieve) -> completely multiplicative. M = max prefix |sum|.
* R = 7 **[from ex1]**: ex1 has M=13 and owner score 32.307692 = 60*R/13. ex2's first 10^6 values are a valid function with M=7, but the file has 10^6+1 tokens, so it is invalid (owner: 0). `ref/1.ref` = 7.
* P = 60R/M if M>=R else min(100, 60+ln(R/M)).

## Known weak points (ranked)
1. 247: m_std is my own heuristic length (unknown owner value); feasibility rule and all validity checks are solid.
2. 207: H is my own heuristic; B calibrated on ex1's single non-zero score. Validity rules are solid.
3. 205: no positive evidence; relies on my reading of ops 1-4 (verified against the statement example and independent brute force).
4. 183: R values are taken from ex1's grades (cases 2-10 must equal ex1's size exactly because the owner gave 60.000000).
5. 111/42/48/83/229/27: formulas and references reproduce every owner score; remaining risk is only unseen submission shapes (e.g. 42 angle exactly 180, 229 wrong claimed length, 111 sets between floor(sqrt(n/2)) and R).
