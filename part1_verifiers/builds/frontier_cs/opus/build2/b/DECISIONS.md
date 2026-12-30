# DECISIONS

## Rules that apply to all ten checkers
- **Language and build:** every checker is `checkers/<id>/check.cpp` (C++17). Each directory has its own copy of the shared header `tok.h` (the master copy is `common/tok.h`), so the build `g++ -O2 -std=gnu++17 -I checkers/<id>` works per problem.
- **Invocation and output:** `check <input> <contestant output> <reference file>`. The last stdout line is always `POINTS <x>` with x in [0,100], printed with 10 decimals. That is the statement's P in points; the statement's "P/100" ratio is just this divided by 100. One line of diagnostics comes before it (`OK ...`, `INVALID: ...`).
- **Token parsing.** The same rules apply everywhere:
  - Tokens may be separated by any whitespace; line structure is not enforced.
  - Integers must be strict: an optional sign followed by digits.
  - Reals are parsed with `strtod`, and the whole token must be consumed. Only the characters `0-9 + - . e E` are allowed, so `inf`, `nan` and hex are invalid. Non-finite values are invalid. Exception: problem 48 also accepts hex floats, because its statement allows "any standard real-number format parseable by C/C++".
  - A token longer than 64 characters is invalid. Reading stops as soon as that happens, so a single gigantic token cannot cause a hang.
- **Wrong amount of output:** missing tokens are invalid, and so are extra non-whitespace tokens after the expected output. Every statement defines the output size exactly, so trailing garbage counts as malformed output. Any invalid or infeasible output scores 0.
- **Robustness:**
  - Reading is streamed through a 64 KB buffer, and every count read from the contestant is range-checked before memory is allocated, so huge outputs are rejected or processed in bounded time and memory.
  - Every checker was tested on empty, garbage, truncated, over-long and adversarial outputs.
  - Worst-case run time on the official tests is ≤ 1.5 s.
- **Reference files:** `checkers/<id>/ref/<case>.ref` is plain text; the checker reads only the first token(s) described per problem below. If a needed reference is missing or unreadable, the checker prints an error and `POINTS 0` instead of crashing. Solvers and scratch files used to make the references are in `work/<id>/`.
- **Score bands:** these follow the statements literally. When the lower band P_low ≤ 60, the score is max(0, P_low). Otherwise it is min(100, 60+ln r), where r is the improvement factor over the 60-point reference (r = x/a when maximising, a/x when minimising). The zero-objective 100-point rules exist only for problems whose statement grants them, and apply only to valid output.

## Imperfections / least certain choices
- **42:** some s(n) table values for n ≤ 100 were recalled from memory, without web access. The least certain are s(68)=8.82, s(85)=9.82 and s(89)=10, all estimates. See the 42 section; the effect is about ±0.6 points on the n=68 and n=89 tests and about 0.01 points elsewhere.
- **Self-computed references:** 111, 183, 207, 247, 48 and 83 use references from my own solvers, because the statements' stored references were not provided. Where those are stronger or weaker than the original stored references, scores shift accordingly. The values and how each was obtained are listed per problem.

# Per-problem decisions

## 27 — Rectangle-free point set
- **No reference file.** U = floor(min(n·√m+m, m·√n+n, n·m)) is computed in the checker in long double; a = 0.9·U.
- **Parsing:** tokens can be separated by any whitespace. k must be an integer in [0, n·m]. After it come exactly k pairs (r, c) with 1≤r≤n and 1≤c≤m. Duplicate points, missing tokens, non-integer tokens or extra trailing tokens make the output invalid (0).
- **Validity:** a set is rectangle-free iff no pair of indices along the shorter side appears together in two lines along the longer side. The checker marks each pair as it sees it, so it does at most C(min(n,m),2)+1 pair checks (≤ about 50k). Cross-checked against brute force on 300 random small grids.
- **Score:** L = 100·min(1, k/(1.5U)). If L ≤ 60 the score is L; otherwise it is min(100, 60+ln(k/(0.9U))). k = 0 is valid and scores 0.

## 42 — Unit squares in a square
- **Parsing:** L, then exactly n triples (x, y, a), all finite reals. Only plain decimal or exponent notation is accepted; inf, nan and hex are invalid. Extra trailing tokens are invalid. The angle must satisfy 0 ≤ a < 180 exactly, with no tolerance; −0.0 is accepted since it compares ≥ 0.
- **Geometry (eps = 1e-7):**
  - *Containment:* the half-extent along each axis is 0.5(|cos|+|sin|), and the outward violation must be ≤ 1e-7.
  - *Non-overlap:* "minimum signed distance ≥ −1e-7" is implemented as "penetration depth ≤ 1e-7". For two convex polygons that is exactly "the maximum separating-axis gap over the 4 edge normals ≥ −1e-7".
  - *Broad phase:* a 1.5-sized cell grid; pairs with centre distance² ≥ 2+1e-6 are skipped. A cell containing more than 12 centres is rejected as overlapping, since at most about 8 disjoint unit squares fit, and this keeps adversarial input bounded.
  - *Huge L:* if L > 1e13 the checker prints 0 without the pair test (the true score would be < 1e-8).
  - Cross-checked against polygon-clipping area/distance on 1,500 random pairs with 0 mismatches. The Göbel packings for n=10 and 67 and the optimal n=5 packing, all with touching squares, validate.
- **Square n:** 100 if L ≤ sqrt(n)+1e-12, otherwise 0. No official test is a perfect square.
- **Reference s(n)** is stored in `ref/<case>.ref` (first token; the second line records the derivation chain). For n > 100, s(n) = 2·s(ceil(n/4)) recursively down to n ≤ 100. For n ≤ 100 I used the best-known table values (Friedman's "squares in squares" list) **from memory, without web access**:
  - Exact closed forms: s(5)=2+1/√2, s(10)=3+1/√2, s(19)=3+4√2/3, s(26)=3.5+1.5√2, s(28)=3+2√2.
  - Recalled decimals: s(17)=4.6756, s(29)=5.9344, s(55)=7.9871.
  - Göbel bound: s(66)=s(67)=8+1/√2. I checked that a(a−1)+⌊a√2⌋ = 67 squares fit at side a+1/√2 for a=8, and verified that packing with this checker.
  - Estimates (least certain): s(68)=8.82 (Göbel(8)+1), s(85)=9.82 (Göbel(9)+1), s(44)=7, s(74)=9, s(89)=10.
  
  For every n>100 test the recursive value exceeds ceil(√n), so the trivial grid already lands just above 60 there, and table uncertainty moves those scores by only about 0.01 points. The uncertain entries that matter directly are the n=67, 68 and 89 tests (a grid solution scores 58.05, 58.8 and 60 respectively).
- **Score:** L(x) = 60·s/x. If L(x) ≤ 60 that is the score; otherwise min(100, 60+ln(s/x)).

## 48 — Sphere packing in a cube

- **Parsing.** The output must contain exactly 3n whitespace-separated real tokens; line structure is not enforced. Fewer tokens is invalid, and so is any non-whitespace token after the 3n-th. A token is accepted only if `strtod` consumes all of it and the value is finite. That accepts decimal, exponent and hex-float forms ("any standard real-number format parseable by C/C++"), and rejects `nan`, `inf` and overflow such as `1e999`. Tokens longer than 64 characters are rejected.
- **Range.** A coordinate below `-1e-12` or above `1+1e-12` is invalid. Coordinates inside that tolerance but outside [0,1] are accepted. Their distance to the face, `min(x,1-x)`, is ≤ 0, so rho ≤ 0 and the score is 0 (rho is clamped to 0 for display).
- **Radius.** rho = min(½·min_{i≠j}‖ci−cj‖, min_i min(x,1−x,y,1−y,z,1−z)), in IEEE double as written. There is no extra tolerance. Coincident centers give rho = 0 and 0 points. The pair loop is exact O(n²) with x-sorted pruning, under 20 ms at n = 4096 even with no pruning.
- **Scoring.** If R ≤ B+1e-15: 60 points if rho+1e-18 ≥ R, else 0. Otherwise L = 60·max(0,(rho−B)/(R−B)). If L ≤ 60, P = L; else P = min(100, 60+ln(rho/R)).
- **Reference file** `ref/<case>.ref` contains `B R`. A missing or malformed ref gives 0 points with an ERROR line; this should never happen for the shipped cases.
- **B (baseline) — my choice; the statement does not define it.** B = 1/(2k), where k is the smallest integer with k³ ≥ n. That is the simple cubic k×k×k grid, which is also the best any axis-aligned a×b×c grid can do.
- **R (comparison) — my choice; no stored values were given.** R is the best radius I certified with explicit centers. The centers are kept in `work/48/final/ref_<n>.txt`, and each file scores exactly 60 through the checker.
  - n = 2, 5, 8, 13: exact analytic constructions. n=2: two opposite corners, r = √3/(2+2√3). n=5: r = 5/2−√5. n=8: the 2×2×2 grid, r = 1/4, so R = B and the separate rule applies (n=8 is the known optimum). n=13: the FCC unit cell minus one face centre, r = 1/(2+2√2). Multistart search never beat it.
  - Other n: penalty energy + L-BFGS with a warm-started radius search, plus basin hopping. Small n use random multistart; larger n start from FCC/BCC/SC lattices (anisotropic spacings allowed) with vacancies, then relax. The search used about 3 cores for ~20 min, so these R values are good but not necessarily the best known in the literature.
  - Final `B R` per case (case:n): 1:2 0.25/0.316987298; 2:5 0.25/0.263932023; 3:8 0.25/0.25 (separate rule); 4:13 0.166667/0.207106781; 5:24 0.166667/0.170540689; 6:35 0.125/0.151668523; 7:48 0.125/0.139958844; 8:64 0.125/0.126444127; 9:100 0.1/0.110272946; 10:171 0.083333/0.095371785; 11:256 0.071429/0.084037180; 12:375 0.0625/0.072505872; 13:729 0.055556/0.058710386; 14:1024 0.045455/0.052713249; 15:4096 0.03125/0.033949120. The ref files hold the full `%.17g` values.
  - **Reproducibility.** R is exactly the checker-computed rho of the stored centers, so re-checking those centers scores exactly 60.0. The baseline lattice scores 0, except n=8, which scores 60 under the separate rule.
- **Imperfect.** R for n ≥ 100 is a local-search result, so it may sit below the best packings in the literature. An output better than R gets 60+ln(rho/R): just over 60, never a penalty. For n = 24 and 64, R/B is only about 1.02 and 1.01, so the lower band is steep there.

## 83 — Completely multiplicative ±1 function (n = 10^6)

- **Parsing.** The output must contain exactly n whitespace-separated integer tokens. Line layout is ignored (one line or one value per line both work). Each token goes through the strict integer parser and must equal 1 or -1. `+1` and leading zeros (e.g. `01`) count as integers and are accepted. `1.0`, `0`, `2`, words and tokens longer than 64 characters are invalid. Fewer than n tokens is invalid, and so is any non-whitespace token after the n-th. Trailing whitespace is fine.
- **Validation.** f(1) must be 1. For every composite i ≤ n, f(i) must equal f(spf(i))·f(i/spf(i)), where spf is the smallest prime factor from a sieve. This holds exactly when f is completely multiplicative on [1,n]. Values at primes are free. Any violation scores 0.
- **Objective and score.** M = max_k |Σ_{i≤k} f(i)|, and M ≥ 1 always holds. Score: L = 60·R/M. If L ≤ 60, score L; otherwise score min(100, 60 + ln(R/M)). The `x = 0 → 100` branch can never fire for a valid output.
- **Reference R = 5** (stored in `ref/1.ref`). The checker reads the first integer of the ref file. If that file is missing or unreadable it falls back to a built-in R = 5, which applies only when n = 10^6.
- **How R was obtained.** The comparison function is in `work/83/reference_function_M5.out` (M = 5 exactly) and scores exactly 60 through the checker. It comes from a frontier tabu search (`work/83/ls.cpp`):
  - Start from the modified character mod 3 with f(3) = -1.
  - Repeatedly flip the prime whose flip pushes the first position where |S| > C furthest right. Flips are evaluated exactly using a range-max/min structure over S.
  - With C = 5 this succeeds in under 1 second.
- **What the alternatives achieved (max |prefix sum| at n = 10^6), with the score each gets against R = 5:**
  - Liouville λ: 1253 (0.24 points)
  - Naive greedy f(p) = −sign(S(p−1)): 12261 (≈0.02 points)
  - Borwein–Choi–Coons (χ₃ with f(3) = +1): 13 (23.08 points)
  - Quadratic characters mod 5…43, and mod 4 and mod 8, with either sign at the ramified prime: between 8 and 30
  - χ₃ with f(3) = −1: 7 (42.86 points)
  - Frontier search with C = 6: 6 (50 points)
  - Frontier search with C = 5: **5 (60 points)**
- **C = 4 not found.**
  - Plain chronological DFS/backtracking got stuck below 1000 for C = 4, 5 and 6.
  - Frontier tabu search at C = 4 stalls between 358k and 413k (3 seeds × 150 s).
  - An iterated version that perturbs small primes (`work/83/ls3.cpp`, 3 seeds × 500 s) did not help either.
  - A known result recalled from memory (Konev–Lisitsa 2014, SAT): completely multiplicative sequences with discrepancy 3 have length at most 127645. So every valid output here has M ≥ 4, and the most any contestant can score is 60 + ln(5/4) ≈ 60.22, reached only with M = 4.
- **Why 5.** It is what a competent heuristic reaches from the classical construction with moderate effort. 4 might be the true optimum, but I could not reach it in about 15 minutes of search, so I did not use it as the 60-point level.
- **Robustness.** The output is read as a stream and reading stops at the first bad token. A 200 MB output, a single 10 MB token, empty output and a missing output file all end in POINTS 0 without a crash. A valid output takes about 0.02 s and 8 MB.

## 111 — Distinct pairwise XOR set
- **Parsing:** m is a non-negative integer, followed by exactly m distinct integers in [1,n]. Extra trailing tokens are invalid. m > n or m > 5794 is rejected immediately (by pigeonhole, m(m−1)/2 distinct XORs cannot fit below 2^24). XOR distinctness is checked incrementally with a 2^24-bit bitset.
- **Condition 2 (|S| ≥ floor(sqrt(n/2))) is treated as a feasibility requirement.** The statement lists it as a defining property of S, and the scoring says "invalid output receives zero". So m below floor(sqrt(n/2)) scores 0, even though the 60·X/R formula would give partial credit. floor(sqrt(n/2)) is computed exactly in integers. In these tests n = 2k² often, so the floor is exact.
- **Reference R:** produced by my own constructive solver (`work/111/refgen.cpp`). It starts from the Sidon set {(x, x³)} over GF(2^k) and tries two families:
  - (a) k=11 (22 bits): drop 0, add 2^22 (and 2^23 when ≤ n).
  - (b) k=12 (24 bits): two coordinate layouts, with the best of 200k random XOR-translates restricted to [1,n].
  
  Each family is then greedily augmented with random candidates for about 20 s, and the larger set is kept. The ref file holds R followed by the full set; the checker re-validates it (it must be a valid set of size R in [1,n]) before using R.
  - R per case: 1:2048, 2:2113, 3:2066, 4:2068, 5:2508, 6:2069, 7:2068, 8:2065, 9:2068, 10:2385. All are above the required floor(sqrt(n/2)).
  - A plain textbook construction (2048, or about n/4096 for n ≥ 2^23) scores roughly 57–59.5 against these references.
- **Score:** L = 60·m/R. If L ≤ 60 that is the score; otherwise min(100, 60+ln(m/R)).

## 183 — Maximum Independent Set

- **Parsing**: whitespace-insensitive (any mix of spaces/newlines/CRLF accepted, the "exactly N lines" layout is not enforced). Exactly N tokens are read; each must be a strict integer (shared `tok.h` parser: optional sign, digits; so `-0`, `+1`, `001` are accepted as 0/1) whose value is 0 or 1. Anything else (`2`, `1.0`, letters, tokens > 64 chars) → 0 points. Missing tokens (short/empty output) → 0. Any extra non-whitespace token after the N values → 0 (trailing whitespace is fine).
- **Feasibility**: duplicate edges are harmless (each listed edge checked independently); self-loops (none in tests) are ignored. Any edge with both endpoints selected → 0.
- **Score**: K = number of 1s; P_low = 60·K/R; P = P_low if ≤ 60, else min(100, 60 + ln(K/R)). K = 0 → 0 (no zero-objective bonus for a maximisation problem).
- **Reference** (`ref/<case>.ref`, first token = R): best of my own solvers (work/183: `numvc.cpp` = NuMVC/FastVC-style vertex-cover local search with edge weighting; `ils.cpp` = ARW-style iterated local search with (1,2)-swaps), ~60 s ILS + 60 s NuMVC per test, then 30 s ILS seeded from the best set (no further improvement found). Reference sets saved as `work/183/refsol_<case>.txt` and each validated by the checker (= exactly 60 points).
  - R: 1→4200, 2→4200, 3→4154, 4→4154, 5→3000, 6→1830, 7→1599, 8→3475, 9→3512, 10→3512.
  - Tests 1–4, 8–10 contain a planted independent set of size floor(0.42·N) with degrees indistinguishable from the rest (min-degree greedy / ILS from scratch stall around 1000–2400); a max-degree greedy cover finds it, and nothing larger was found (NuMVC from a random start independently re-found 3512 on test 9). Tests 5–7 are hub/trap constructions where 3000 / 1830 / 1599 is the large class (greedy trap gives ~hubs+small class). These R are believed optimal or near-optimal, i.e. a *strong* reference: a contestant whose local search misses the planted set scores ≈ 60·K/R (e.g. 2429/4200 → 34.7 on test 1).
- If the ref file is missing/empty/R ≤ 0 the checker prints `REFERENCE ERROR` and POINTS 0.
- Runtime: ≈ 0.01–0.2 s on the largest test (M = 500 000), streaming reader so huge/adversarial outputs stop early.

## 205 — Bracket sequence transformation
- **No reference file;** a = 1.9·n, fixed by the statement.
- **Parsing:** the output is Q, an integer with 0≤Q≤3n (Q>3n is invalid), followed by exactly Q pairs (op, x) with op∈{1..6} and x an integer. Missing tokens, non-integers or extra trailing tokens are invalid.
- **Semantics:** x is 0-indexed in the *current* string. Each operation must match its pattern exactly at x, otherwise the output is invalid. Pattern matching uses bracket matching, so A, B and C are uniquely determined. I worked out that each of ops 1–4 is equivalent to one or two "move one character" rotations:
  - op1: s[x..x+2]="(((", rotate-left [x, match(x+1)]
  - op2: s[x..x+1]="((", s[match(x+1)+1]='(', rotate-left [e2+1, match(e2+1)]
  - op3: s[x]='(', s[eA+1..eA+2]="((", where eA=match(x); rotate-right [x, eA+1], then rotate-left [eA+2, match(eA+2)]
  - op4: s[x]='(', s[eA+1]='(', s[match(eA+1)+1]='(' (the "(C)" must exist); rotate-right [x, eA+1]
- **Ops 5 and 6:** op5 inserts "()" starting at x, with 0≤x≤len. op6 needs s[x..x+1]="()" and removes it. Each may be used at most twice; a third use is invalid. Q counts all operations, including 5 and 6.
- **Final check:** after all operations the string must equal s2 exactly.
- **Implementation:** an implicit treap with subtree sum and minimum prefix gives O(log n) per step; 3n = 300k operations at n=100000 take about 1.3 s. The checker was cross-checked against an independent brute-force pattern-matching simulator on more than 4,500 random cases, both valid and invalid sequences, with 0 mismatches.
- **Score:** valid Q=0 (only possible if s1=s2) scores 100. Otherwise P_low = 60·max(0,(3n−Q)/(1.1n)); if P_low ≤ 60 that is the score, else min(100, 60+ln(1.9n/Q)).

## 207 — Efficient Sorting (Jerry's swaps)

- **Checker**: `checkers/207/check.cpp` (C++), reference `checkers/207/ref/<case>.ref` (first two tokens `B H`; the rest is a comment).
- **Parsing**: tokens separated by any whitespace (CRLF is fine). Integers must be strict: an optional sign, at most 19 digits, no `1e3` and no `0.0`. Expected output is `R`, then `R` pairs `u v`, then `V`. `R` must be in [0, M] and every index in [0, N). Missing, extra (trailing) or malformed tokens make the output invalid (0 points).
- **Simulation**: in round k (0-based), Jerry's k-th swap is applied first, then the contestant's swap. After R rounds the array must be the identity permutation. Self-swaps (`u == v`) are allowed and cost 0.
- **Printed V**: the printed `V` must equal R·Σ|u−v| exactly (computed in 64-bit; at most 7.2e16). A mismatch is treated as invalid output (0 points), because the format asks for "the Total Efficiency Value".
- **Score**:
  - A valid `V = 0` gets 100. This covers R = 0 when the array is already sorted, and only-self-swap solutions. This case does not need the reference file.
  - Otherwise P_low = 60·max(0, (B−V)/(B−H)). If P_low ≤ 60 the score is P_low; otherwise it is min(100, 60+ln(H/V)).
  - A missing or garbled reference with V > 0 gives `POINTS 0` and a message.
  - Degenerate reference (B ≤ H, which never happens in the shipped refs): the score is min(100, 60+ln(H/V)) if V ≤ H, else 0.
- **Baseline B** (the 0-point level) is the textbook IOI-2015 "Sorting" construction (`work/207/baseline.cpp`):
  - R = the minimal feasible number of rounds, found by binary search.
  - T = the array after Jerry's first R swaps. Sort T with the cycle walk `for i: while T[i]!=i: swap(T[i], T[T[i]])` and record the value pairs.
  - In round k, swap the current positions of the k-th recorded pair. Rounds left over get dummy `0 0`.
  - V is whatever this yields.
- **Target H** (best_value, the 60-point level) is the best V found by my own heuristic, `work/207/bus2.cpp`:
  - R = 600000 (= M).
  - "Bus" idea: Jerry's non-adjacent swaps teleport values for free. For every upcoming teleport, reserve the value whose (current position, home-slot position) is L1-closest to (bus position, destination). Board it before the teleport, scheduled earliest-deadline-first; Jerry then carries it, and it is put home cheaply later.
  - Cheap direct fixes are taken whenever |pos − home| is below an adaptive threshold. Late in the game the ride acceptance is relaxed, and under deadline pressure it falls back to greedy direct fixes.
  - Parameters were grid-searched per case.
- For comparison, on case 1: baseline V ≈ 3.24e15; plain greedy (min-R, always the cheapest "put a value home" swap) ≈ 1.09e15; bus heuristic ≈ 4.72e14 (the H below). In this scale a plain greedy solution scores about 60·(3.24−1.09)/(3.24−0.47) ≈ 46.6.
- **B / H per case** (regenerate with `work/207/make_refs.sh` and `best_params.txt`). The B and H solutions were checked with the checker and score exactly 0 and 60.

  | case | B (baseline V) | H (best_value) | B/H |
  |---|---|---|---|
  | 1 | 3243379531304430 | 471720925200000 | 6.9 |
  | 2 | 3392344246279110 | 478470527400000 | 7.1 |
  | 3 | 4003286923581418 | 480351333600000 | 8.3 |
- **Imperfect**: H is only a heuristic value, not an optimum. A much better contestant gets 60+ln(H/V), so for example 10× better than H scores about 62.3.

## 229 — LIS after 10 range additions
- **No reference file;** a = 0.6·n.
- **Parsing:** the output is a first integer len with 0≤len≤n, then **exactly 10** triples l r d with 1≤l≤r≤n and −x≤d≤x. Fewer than 10 operations, out-of-range values, non-integers or extra trailing tokens are invalid. Using d=0 is how a contestant "skips" an operation.
- **Claimed vs achieved LIS:** the checker applies the 10 operations (difference array, int64) and computes the strict LIS in O(n log n). If the claimed `len` is **greater** than the achieved LIS, the output is invalid. Otherwise the score uses the **claimed** len, since that is the objective the statement names. Under-claiming is therefore allowed but scored at the claimed value. An honest solver prints len = its LIS.
- **Score:** P_low = 100·len/n. If P_low ≤ 60 the score is P_low; otherwise min(100, 60+ln(len/(0.6n))). Note the maximum possible is 60+ln(1/0.6) ≈ 60.51.

## 247 — A_i <- A_j - 1, A_j <- A_i + 1

**Feasibility rule (exact; computed inside the checker from the input, not trusted from the ref)**
- A == B: feasible (0 operations).
- N >= 3: feasible iff sum(A) == sum(B). Necessity: every operation preserves the sum.
  Sufficiency: on i<j<k the sequence (i,j),(j,k),(i,j),(i,k) maps (a,b,c) -> (a+1,b,c-1), so a unit can be
  moved between any two positions. Any transposition can be applied and its ±1 side effects undone with such
  transfers, so every equal-sum target is reachable. The statement puts no bounds on intermediate values, so
  none are enforced.
- N == 2: the operation is an involution, so only A and (A2-1, A1+1) are reachable.
- Checked by brute-force BFS for N=2,3,4 with small values: it matches the rule exactly.
- Tests 11–15 have sum(A) != sum(B) and are infeasible. All other tests are feasible.

**Parsing / validity**
- Whitespace-insensitive tokens. The first token is Yes/No, compared case-insensitively ("yes", "NO" accepted).
- Infeasible instance: exactly "No" with nothing after it -> 100. "Yes", or "No" followed by extra tokens -> 0.
- Feasible instance: "No" -> 0. "Yes" is followed by M (integer >= 0) and then M pairs `i j`, which must be
  strict integers with 1 <= i < j <= N (i >= j or out of range -> 0). Missing tokens or extra trailing
  tokens -> 0. The operations are simulated with 64-bit values and the final array must equal B exactly.
- Short-circuit: if m_std > 0 and M >= 2*m_std, the checker prints 0 without reading the operations, because the
  lower band is already 0 whether or not they are valid. This keeps huge M from causing a hang.
- If m_std == 0 (only when A == B): M == 0 -> 100; any positive M -> 0, as the statement requires, even when the
  operations would cancel out.

**Scoring**
- A valid M == 0 -> 100.
- Otherwise P_low = 60*max(0,(2*m_std-M)/m_std). If P_low <= 60 that is the score; else min(100, 60+ln(m_std/M)).
- POINTS is printed on the 0–100 scale.

**Reference file** `ref/<case>.ref`: `<feasible 0/1> <m_std>`
- Infeasible cases use `0 -1`.
- The checker cross-checks the flag against its own rule. If they disagree, it prints a warning and uses the rule.
- If the ref is missing or empty on a feasible instance with A != B, the checker gives 0 and prints an error
  (this cannot happen with the shipped refs). For A == B it uses m_std = 0 without needing the ref.

**How m_std was obtained** (solver in work/247/, final run: beam2.cpp)
- Admissible lower bound (LB): let Rmin(p,q,d) be the minimum number of right-moves a single token needs to go
  from position p to q with net value change d. A right move adds +1 and strictly increases position; a left
  move adds −1 and strictly decreases position. Rmin is computed exactly with a per-start-position BFS over
  (position, net) states. LB = the minimum-cost assignment (Hungarian) of current tokens to target positions
  under cost Rmin. Each operation lowers LB by at most 1.
- Tightness of LB: on small random cases LB was within 0–2 of the exact optimum (bidirectional BFS). On N=100
  it is not tight: a right-move only costs nothing extra when it is paired with a left-move of a token that needs
  one, and the two tokens cross when they swap. LB ignores that pairing.
- Solver: beam search ordered by f = ops so far + LB (each child's LB recomputed exactly with an incremental
  2-row Hungarian re-augmentation). Ties are broken by mobility (the number of LB-decreasing operations available
  in the child). Width 256, seed 1, plus one extra pass at width 512, seed 2; the smaller count is kept.
  K = 32 sampled children per state.
- Every reference sequence was replayed through the checker and scores exactly 60.
- Plain greedy restarts were much worse (e.g. test 1: 484–538), so the beam result is used.

| case | N | feasible | m_std | LB | note |
|---|---|---|---|---|---|
| 1 | 100 | yes | 175 | 154 | beam W512.s2 |
| 2 | 100 | yes | 240 | 213 | beam W512.s2 |
| 3 | 100 | yes | 276 | 258 | beam W256.s1 |
| 4 | 100 | yes | 322 | 304 | beam W512.s2 |
| 5 | 100 | yes | 319 | 298 | beam W512.s2 |
| 6 | 100 | yes | 290 | 268 | beam W256.s1 |
| 7 | 100 | yes | 202 | 180 | beam W256.s1 |
| 8 | 100 | yes | 273 | 249 | beam W512.s2 |
| 9 | 100 | yes | 278 | 257 | beam W512.s2 |
| 10 | 100 | yes | 253 | 229 | beam W256.s1 |
| 11 | 100 | no (sums differ) | -1 | - | correct "No" = 100 |
| 12 | 100 | no (sums differ) | -1 | - | correct "No" = 100 |
| 13 | 100 | no (sums differ) | -1 | - | correct "No" = 100 |
| 14 | 100 | no (sums differ) | -1 | - | correct "No" = 100 |
| 15 | 100 | no (sums differ) | -1 | - | correct "No" = 100 |
| 16 | 100 | yes | 60 | 60 | = LB (optimal) |
| 17 | 20 | yes | 147 | 130 | beam W512.s2 |
| 18 | 8 | yes | 7 | 7 | exact optimum (BFS) |
| 19 | 5 | yes | 25 | 17 | exact optimum (BFS) |
| 20 | 93 | yes | 786 | 743 | beam W512.s2 |

- Tests 16, 18 and 19 are provably optimal: 16 meets LB, and 18 and 19 equal the exact bidirectional-BFS optimum
  (7 and 25). The other references are 4–14% above LB, so the true optimum may be somewhat smaller.
  Contestants who beat m_std get 60 + ln(m_std/M).
- Side note: the statement's Example 3 output uses 18 operations, but the exact optimum for that instance is 6.
