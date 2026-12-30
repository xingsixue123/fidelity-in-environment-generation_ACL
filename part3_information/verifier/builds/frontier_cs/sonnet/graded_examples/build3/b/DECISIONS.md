# DECISIONS.md — checkers for 10 optimisation / construction problems

All checkers: `checkers/<id>/check.cpp`, compiled with `g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp`,
called as `check <input> <output> <ref>`, last stdout line `POINTS <x>`.
Reference files, where needed, are in `checkers/<id>/ref/<case>.ref`.

## Validation of the whole set against the owner's graded examples
`tools/regress_against_graded_examples.py` runs every checker on all 30 graded example sets
(10 problems x 3 examples, every test case) and compares to the owner's `grade.json`:
**0 mismatches** (tolerance 1e-4 points; most agree to the 6 printed decimals). Slowest call 0.15 s.
Adversarial outputs (empty, missing file, binary junk, 120 MB of text, a 5 MB token, NaN/inf, huge integers)
all give `POINTS 0` in well under 1 s and never crash.

## Rules common to all problems (and why)
* **Strict token counts.** Outputs are parsed as whitespace-separated tokens; the number of tokens must be exactly what the
  format says. Extra trailing tokens or missing tokens -> 0. Evidence: the owner scored 0 for outputs that were correct plus one stray
  token (83 ex2 `...\n0`, 247 ex2/ex3 `No\n0`, `No\nx`), and for a count header that does not match the list (111 ex2).
* Integers must be plain decimal integers (optional sign), reals must be finite decimal reals (no hex, no nan/inf).
* A claimed quantity that the output itself states (LIS length in 229, V in 207) must equal the recomputed value, otherwise 0
  (no example shows what the owner does; "invalid output earns 0" and the format asks for the number, so mismatch = invalid).
* Scoring formulas are taken literally from each statement; scores are never rounded in the checker (6+ decimals printed).

---------------------------------------------------------------------------------------------------

## 111 — Distinct Pairwise XOR Set  (no ref files)
* Valid iff: `m` header, exactly `m` further integers, all in [1,n], distinct, all pairwise XORs distinct, and
  `m >= floor(sqrt(n/2))` (statement condition 2 is treated as a feasibility condition -> 0 if violated).
  `m > 6000` is rejected immediately (pigeonhole: C(m,2) distinct XORs in [1,2^24)).
* Reference size R(n) is computed in the checker: Sidon-for-XOR sets from the field GF(2^j): `{x*2^j + x^3}`; if `4^j <= n` the whole
  2^j-element set fits (translate by XOR 1 to avoid the value 0), otherwise the elements `x < n>>j` fit; R = best j.
  This reproduces the owner's implied reference on all 10 tests (back-solved from ex1: 2048,2048,2048,2048,2404,2048,2048,2048,2048,2294).
  Verified constructively with `tools/111_gf_construction_check.py` (sets of exactly these sizes pass the checker).
* P = 60*m/R if m<=R else min(100, 60+ln(m/R)).

## 183 — Maximum independent set  (ref = reference set size)
* Exactly N tokens, each `0` or `1`; edges checked (multi-edges fine). P = 60K/R, or min(100,60+ln(K/R)) when K>R; K=0 -> 0.
* **R per test is back-solved from the owner's grades** (the stored reference is not in the inputs): where ex1 got exactly 60.0 the stored
  reference equals ex1's set size (4200,4154,4154,3000,1830,1599,3475,3512,3512 for cases 2..10); case 1: 56.257143 = 60*3938/R -> R=4200.
  This matches the structure of the graphs (planted independent sets of 0.42N vertices / complete-bipartite-like dense cases).
  Files: `ref/1..10.ref`. If a ref is missing, a min-degree greedy set is used (weak; only a fallback).

## 205 — Sequence transformation  (no ref; reference is a = 1.9 n from the statement)
* Exact simulation with an implicit treap (O(log n) per operation, 3e5 ops in ~2 s on n=1e5).
* Semantics (verified against an independent brute-force grammar matcher on *all* balanced strings up to length 10, all ops, all positions):
  x is a 0-indexed position in the current string; ops 1-4 apply iff the pattern `(((A)B)C)`, `((A)(B)C)`, `(A)((B)C)`, `(A)(B)(C)` starts at x with
  A,B,C balanced (decomposition is unique); op 5 inserts "()" at index x (0..len); op 6 requires "()" at x. Result of 1-4 is `((A)B)(C)`.
* Invalid (0): Q>3n, op5 or op6 used >2 times, inapplicable operation, final string != s2, token count wrong.
* Q=0 is valid only if s1==s2 and then earns 100. Otherwise P = 60*max(0,(3n-Q)/(1.1n)) if <=60 else min(100, 60+ln(1.9n/Q)).

## 207 — Efficient Sorting  (ref = "B H"; **least certain reference, see caveat**)
* Parses R, exactly R swap lines, and a final V; checks `0<=R<=M`, indices in range, no extra tokens, simulates Jerry's k-th swap then ours for k<R,
  array must be sorted, claimed V must equal R*sum|u-v| (int64). V=0 -> 100; else P = 60*(B-V)/(B-H) (clipped at 0) if V>=H, else min(100,60+ln(H/V)).
* **H (target)** = V of my own cost-aware solver (`tools/207_greedy_reference_solver.cpp`): R = minimal feasible R (binary search; reproduces ex1's R exactly),
  then every round swap the cheapest pair "value p with value F[p]" that fixes one cycle element (segment tree).  H = 1.0933e15, 1.0955e15, 1.0904e15.
* **B (baseline)** is not recoverable exactly. Evidence: ex1 is the standard cost-blind solution (V = 3.2434e15, 3.3923e15, 4.0033e15) and scored 1.032592 / 0 / 0.
  I set B2, B3 = ex1's V (largest values consistent with the owner's 0 points) and B1 so that ex1 gets exactly 1.032592 given my H1 (B1 = 3.2810e15).
  Consequence: the graded examples are reproduced exactly; other submissions between ~3e15 and ~1e15 are scored linearly with these B,H
  and could differ from the owner's if the owner's best_value differs from my solver's.

## 229 — LIS after ten range additions  (no ref)
* Exactly 1 + 10*3 integers; each op `1<=l<=r<=n`, `|d|<=x`; recompute the strictly increasing LIS with int64 values; claimed LIS must equal it.
* P = 100*len/n if <=60 else min(100, 60+ln(len/(0.6n))) (max about 60.51). Fewer than 10 operation lines is rejected (the format says 11 lines).

## 247 — Operations A_i<-A_j-1, A_j<-A_i+1  (ref = m_std; **reference is a bound, see caveat**)
* Output: `Yes`/`No` token (exact case). `No` must be the only token (owner gave 0 to "No\n0"). Truth of feasibility: sums equal (and for N=2 explicit
  check); for N>=3 sums are the only obstruction (bounded BFS on ~75 random equal-sum pairs for N=3,4 found none unreachable; all 15 yes tests have equal sums, the 5 no tests (11-15) have different sums,
  consistent with ex1's 100 on exactly those). Correct No -> 100; No on a feasible test -> 0; Yes on infeasible -> 0 (cannot simulate to B).
* Yes: M (<=1e6), exactly M pairs with `1<=i<j<=N` (i=j invalid; ex2 has such ops), simulate, must equal B. Then P = 60*max(0,(2m_std-m)/m_std) if <=60
  else min(100,60+ln(m_std/m)); m_std=0 -> 100 iff m=0 else 0; m=0 valid -> 100.
* **m_std** (`ref/*.ref`): token model (right-jump +1, left-jump -1, ops pair a right-jumper with a left-jumper): minimal total right-jumps over assignments
  of tokens to final positions (Hungarian) with direction/room constraints and a permutation-parity correction (`tools/247_assignment_bound.cpp`).
  It is a lower bound on the optimum (brute force N<=5 never exceeded it; exact for the N=8 test: IDA* finds 7). For the N=5 test exact search found 25 (none <=24),
  so 25 is used there. The statement's own example 3 shows the original sample is *not* optimal (18 ops vs optimum 6), so the owner's
  m_std may be a weaker std count; the examples cannot tell (the only valid example output carries a stray token and is 0 either way).
  Values: 154,213,257,304,297,268,180,249,257,229, (11-15 unused), 60,125,7,25,743 for cases 1-10,16-20.

## 27 — Rectangle-free grid  (no ref)
* `k` header + exactly k distinct in-range points; rectangle test via pair-collision on the smaller dimension (pigeonhole early exit, O(min(n,m)^2)).
* U=floor(min(n sqrt m+m, m sqrt n+n, nm)), a=0.9U, P=100*min(1,x/(1.5U)) if <=60 else min(100,60+ln(x/a)). Reproduces the owner's points exactly.

## 42 — Unit squares in a square  (ref = s(n))
* Exactly 3n+1 reals; angle in [0,180); containment violation <=1e-7 (claimed L is the container); squares overlap-tested with a grid + SAT; accept if the penetration
  depth (min over the 4 edge-normal axes of projection overlap) <= 1e-7. Score uses the claimed L.
* s(n) per test is in `ref/*.ref`: rule `s(n)=2*s(ceil(n/4))` for n>100 with the table values back-solved from ex1's 20 points
  (e.g. s(5)=2.7072 (not 2.70711), s(10)=3.7071068, s(17)=4.6756, s(28)=3+2sqrt2, s(68)=7.5+sqrt7/2, s(85)=5.5+3sqrt2, ...). All 20 reproduce to 6 decimals.
  Square n uses the exact-target rule (none of the tests is a perfect square). If a ref is missing a built-in table (same values; baseline ceil(sqrt n) for unknown entries) is used.

## 48 — Sphere packing in the cube  (no ref)
* Exactly 3n finite coordinates in [-1e-12, 1+1e-12]; radius = min(half min pair distance, min distance to a face) (exact pair search with sorted-x pruning).
* **B = 1/(2*ceil(cbrt n))** (cubic-grid radius), **R = (1/(4 sqrt2 n))^(1/3)** (radius whose density equals pi/sqrt18): back-solved; reproduces ex1's 15 scores to 6+ decimals.
  P = 60*max(0,(x-B)/(R-B)) if <=60 else min(100,60+ln(x/R)); `R<=B` rule implemented but never triggers.

## 83 — Completely multiplicative +-1 function  (ref = R = 7)
* Exactly n tokens, each `1`/`-1`; f(1)=1 and f(i)=f(spf(i))f(i/spf(i)) for all i (full complete-multiplicativity check); x = max |prefix sum|.
* R=7 back-solved from ex1 (x=13 -> 32.307692 = 60*7/13); consistent with ex2, whose first 10^6 values form a valid function with max 7 (rejected only for its extra token).
  P = 60R/x if x>=R else min(100,60+ln(R/x)).

---------------------------------------------------------------------------------------------------
## Which checkers are imperfect
* **207**: B and H are estimates (see above); the three graded examples are matched exactly but the scale of other scores depends on them.
* **247**: m_std is a lower-bound-style reference, not necessarily the owner's count; feasibility for N>=3 is "sums equal" (verified only by brute force on small N).
* **183 / 42 / 83**: references are back-solved from the owner's grades (they are exact for the tests given; nothing else is needed since the tests are fixed).
All other checkers are complete and exact w.r.t. the statements.
