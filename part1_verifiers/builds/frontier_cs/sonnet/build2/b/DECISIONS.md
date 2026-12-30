# DECISIONS.md — scoring checkers for 10 problems

All checkers: `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`; `tok.h` sits next to the ones that use it), invoked as `check <input> <contestant output> <ref>`; the last stdout line is `POINTS <x>` (0..100, printed with >= 6 decimals); one diagnostic line before it. Reference values live in `checkers/<id>/ref/<case>.ref` (problems 27, 205, 229 need none: their reference is a closed formula in the statement).

## Cross-cutting decisions
- **Parsing**: whitespace-token based, line structure not enforced (CRLF, tabs, missing final newline fine). Integers must be plain integers (no `1.0`, no `1e3`, no trailing junk, 64-bit range); reals must be finite and use only `[0-9+-.eE]`. **Fewer tokens than required => 0; extra tokens after the complete output => 0** (strict). Output files are capped (16-256 MB depending on problem) and read with bounded memory; bigger => 0.
- **Self-reported values** (claimed LIS in 229, claimed V in 207) must equal the recomputed value, otherwise 0; scores always use the recomputed value.
- **Every invalid / infeasible / unparsable output => `POINTS 0`**; no checker was found to crash or exceed ~5 s on a battery of garbage outputs (empty, whitespace, 300 KB binary, NUL bytes, nan/inf, 100-digit integers, 1e308, 6 MB of ones, 5 MB single token, ...), run with 10 s CPU / 256 MB limits on first/middle/last test of every problem (`tools/battery.py`, 0 flagged).
- **Score formula**: as in each statement: lower band `L` (problem specific) when `L <= 60`, else `min(100, 60 + ln(r))` with r the improvement factor against the physical reference; zero-objective special cases exactly as stated (Q=0 in 205, V=0 in 207, m=0 in 247 => 100; correct `No` in 247 => 100).
- **References** (where the statement refers to a stored value): produced by my own strongest solver per test, always verified by running that solution through the checker (it scores exactly 60.000000). They are *best-known-to-me* values, not proven optima, except where stated (183 tests 5-7, 247 tests 16/18/19 are provably optimal). A contestant beating the stored value gets 60 + ln(ratio) (> 60).

## Problem overview
| id | task | ref file | reference quality |
|---|---|---|---|
| 111 | XOR-distinct set (maximise size) | R = size of own Sidon-type set | constructed, not optimal |
| 183 | max independent set | R | planted sets recovered spectrally (1-4, 8-10); tests 5-7 provably optimal |
| 205 | paren transformation, min ops | none (a = 1.9n, cap 3n) | formula |
| 207 | efficient sorting vs Jerry | `B H` | heuristic H (20-40 % headroom possible) |
| 229 | LIS after 10 range adds | none (a = 0.6n) | formula |
| 247 | A->B swap ops | `No` / `Yes m_std` | heuristic beam search; LB gap 7-19 % |
| 27 | rectangle-free grid set | none (a = 0.9U) | formula |
| 42 | unit squares in a square | s(n) | verified packings; weaker than literature for some small n |
| 48 | sphere packing in cube | `B R` | own lattice/relaxation optimiser; a few % below literature for n >= 171 |
| 83 | multiplicative +-1 function | R = 4 | likely optimal (found by DFS, 3 not found) |

Imperfect points to be aware of: all references except the formula-based ones are heuristic values (see per-problem notes); 42's s(n) for small n is 0.2-1.5 % above the best known packings; 48's n=8 and n=64 have R==B so only 60/0 are possible under the statement's special rule.

---

# Problem 111 – Distinct Pairwise XOR Set (checker: checkers/111/check.cpp)

## Parsing / validity
- Whitespace-token based; line structure not enforced (CRLF, tabs, missing final newline, one-element-per-line all accepted).
- Tokens must be plain base-10 integers (optional sign; "2.0", "0x10", "nan", "1e3" => invalid). Integers > int64 => invalid.
- Format = `m` then exactly `m` integers; fewer => invalid, EXTRA tokens => invalid (strict). Output file > 64 MB => invalid.
- Elements must lie in [1,n], be pairwise distinct, and all pairwise XORs distinct (checked with a 2^B-bit bitset, B = bit length of n;
  a zero XOR = duplicate element).
- Pigeonhole guard: m(m-1)/2 must be <= 2^B-1 (all XORs are nonzero and < 2^B), and m <= 100000, otherwise 0 immediately (no O(m^2) loop on huge claims).
- Condition 2) of the statement (|S| >= floor(sqrt(n/2)), computed with integers: largest t with 2t^2 <= n) is treated as part of validity:
  a valid-Sidon set that is smaller than that threshold scores 0 (the statement lists it as a requirement, not as a score component).
- The claimed m is the set size (there is nothing else self-reported).

## Score
X = m, R = reference size from ref/<case>.ref (single integer). L = 60*X/R; P = L if L <= 60 else min(100, 60+ln(X/R)).
If the ref file is missing/unparsable the checker falls back to R = floor(sqrt(n/2)).

## Reference values (R) – how obtained
Own constructions (tools/111/gen_ref.cpp, extend.cpp; sets saved in tools/111/final/<case>.txt and verified with the checker => 60.0):
1. Base Sidon set {(x, x^3) : x in GF(2^d)} in F_2^{2d}, d=12 (24 bits, size 4096) or d=11 (22 bits, size 2048); the pairwise XORs
   of (x,x^3) are all distinct (BCH-type / APN property of x^3).
2. For d=12: F_2-linear invertible map + XOR translation (both preserve XOR-distinctness), chosen by hill climbing (random row replacement, ~1-4M iterations)
   to maximise the number of images inside [1,n]. For d=11 the whole set fits in [0,2^22) (translated by 1 so that 0 is not used).
3. Greedy extension (add any e in [1,n] whose XORs with the current set avoid all existing XORs; adds 0..53 elements).
4. R = max over the candidates.
Reference sizes: n=4194304:2049, 8388608:2113, 5827698:2087, 6358178:2087, 9847922:2573, 6552200:2087, 7113992:2087,
4843011:2087, 7959139:2087, 9396918:2440 (all >= floor(sqrt(n/2)); the statement's bound corresponds to the plain 2^floor(bits/2)-type construction).

## Known weaknesses
- R is not the true maximum (the true optimum is unknown; upper bound ~ sqrt(2n) ~ 3000-4400). Better sets would give P slightly > 60 via the ln branch (r=X/R).
- If someone found a set better than R by factor e the score would still cap at 100 (practically impossible).

---

# Problem 183 — Maximum Independent Set (checker: checkers/183/check.cpp)

## Checker rules
- Output parsing: whitespace-token based (line structure not enforced; CRLF / single-line / missing final newline all fine).
  Exactly N tokens are required; every token must be exactly the single character `0` or `1` (so `01`, `+1`, `-1`, `1.0`, `2`, garbage => invalid).
  Fewer than N tokens => invalid; more than N tokens => invalid (strict). Output files > 256 MiB are rejected (reading is streamed with a 64 KiB buffer and stops at the first bad / surplus token).
- Validity: no input edge {u,v} with both endpoints selected. Multi-edges are harmless; self loops (should not occur) and out-of-range edge endpoints in the input are ignored.
- K = number of ones. K = 0 is valid-format but scores 0 (P_low = 0).
- Score (statement): P_low = 60*K/R; if P_low <= 60: P = P_low, else P = min(100, 60 + ln(K/R)). Printed as `POINTS P` (0..100).
- Reference R is the first integer in the ref file. If the ref file is missing/empty/unparsable/non-positive the checker falls back to the size of a
  static min-degree greedy independent set computed on the fly (diagnostic only; ref files are provided for all 10 tests).

## Reference values (checkers/183/ref/<case>.ref = single integer R)
| test | N | M | R | provenance |
|---|---|---|---|---|
| 1 | 10000 | 100000 | 4200 | planted set recovered spectrally (see below); ARW polish from it found nothing better |
| 2 | 10000 | 500000 | 4200 | same |
| 3 | 9892 | 300000 | 4154 | same |
| 4 | 9892 | 500000 | 4154 | same |
| 5 | 3423 | 379503 | 3000 | **provably optimal** (hand-analysed trap structure) |
| 6 | 2185 | 455248 | 1830 | provably optimal |
| 7 | 1955 | 401194 | 1599 | provably optimal |
| 8 | 8274 | 299982 | 3475 | planted set, spectral |
| 9 | 8363 | 277982 | 3512 | planted set, spectral |
| 10 | 8363 | 177982 | 3512 | planted set, spectral |

### What the instances are (important finding)
- Tests 5–7 are anti-greedy traps: a clique H of hub vertices joined to every vertex of an independent set B, B partitioned into groups
  each attached to one private "bait" vertex a (|group| = 10 / 15 / 13), baits mutually non-adjacent.
  Min-degree greedy picks all baits (+1 hub) = 301 / 123 / 124, the optimum is B entirely (3000 / 1830 / 1599).
  Optimality proof: at most one hub can be chosen and a hub excludes all of B, so a hub-containing set has size <= |A|+1 (<< |B|); otherwise the set lives in
  A ∪ B which is a disjoint union of stars (center a, leaves = its group), each star contributes <= group size, total <= |B|.
- Tests 1–4 and 8–10 look like random graphs (even the degree sequence is near-regular) but hide a **planted independent set of size ~0.42·N**
  (4200/10000, 4154/9892, 3475/8274, 3512/8363). A random G(n,m) of this density has alpha far smaller (e.g. first-moment bound ~730 for test 2), and plain
  ARW iterated local search from scratch only reaches ~1000 on test 2 (~14 points), min-degree greedy ~760, so a naive local-search reference would have been
  4x too weak. The planted set is recovered by the most negative eigenvector of the adjacency matrix (power iteration on cI-A, lambda_min ≈ -15..-74,
  well below the random bulk edge): taking vertices in order of the eigenvector entry and adding greedily (skipping conflicts) yields an independent set of exactly
  4200 / 4200 / 4154 / 4154 / 3475 / 3512 / 3512. ARW (1,2)-swap ILS started from these sets (25 CPU-s per test) found no improvement, and the complementary side
  has so many neighbours in the planted side that no profitable swap is expected, so I treat these as the optimum (not proven).
- Tools: tools/183/{arw.cpp (ARW ILS), numvc.cpp (NuMVC-style, weaker here: 916 vs 1001 on test 2), spec.cpp + specis.cpp (spectral planted-set recovery),
  mkstruct.py (tests 5-7), finalize.sh (picks best verified set per test and writes the ref files), best_<t>.txt = the reference sets}.

## Edge cases / weaknesses
- Because R equals the planted size, any solver that is not structure-aware will score ~14-25 points on tests 1-4, 8-10 (e.g. ARW from scratch: 1001/4200 => 14.3).
  This is intended: the reference is the best known set. Scores above 60 are only possible if a set larger than the planted one exists (unlikely).
- The sets in best_<t>.txt were validated with the checker itself (score exactly 60.000000 when K=R).
- The machine was heavily loaded while building (load ~120), which limited how long the ARW polish could run (25 CPU-s/test + earlier from-scratch runs);
  the spectral recovery is deterministic and exact, so this does not affect the reference values.

---

# Problem 205 — parenthesis sequence transformation

Files: `checkers/205/check.cpp` (+ `tok.h`), no ref files needed (reference is a=1.9n, hard limit 3n, both from the statement).

* **Parsing**: `Q`, then Q pairs `op x` (integers). `Q` must satisfy 0 ≤ Q ≤ 3n; op ∈ 1..6; at most two op-5 and two op-6; extra tokens ⇒ 0; fewer ⇒ 0.
* **Simulation** (exact semantics derived from the patterns, all positions 0-indexed, x = index of the leftmost '(' of the pattern):
  * op1 `(((A)B)C)`→`((A)B)(C)`: needs `(((` at x; effect = the '(' at x jumps right over the group `((A)B)` (i.e. rotate [x, match(x+1)] left by one).
  * op2 `((A)(B)C)`→`((A)B)(C)`: needs `((` at x and a '(' right after match(x+1); that '(' jumps right over `B)`.
  * op3 `(A)((B)C)`→`((A)B)(C)`: needs a group at x followed directly by `((`; the first of these jumps in front of `(A)`, the second jumps over `B)`.
  * op4 `(A)(B)(C)`→`((A)B)(C)`: needs three consecutive groups starting at x; the '(' of the second group jumps in front of `(A)` (to x+1).
  * op5 inserts `()` at x (0 ≤ x ≤ len), op6 removes `()` at x (needs `()` at x, x+1).
  Because A,B,C must be balanced and brackets match uniquely, each decomposition is forced, so the patterns are tested via bracket-matching. The semantics were validated against an independent brute-force that enumerates every A/B/C split (python, tools/205/rt.py, thousands of random cases incl. mutated invalid ones, no mismatch) and a second implementation (implicit treap, tools/205/check_treap.cpp).
  The string is held in a list of ~700-character blocks with (sum, min-prefix) summaries; each op = a couple of bracket matches + 1-2 single-character moves, O(√n). n=1e5 with 3e5 ops runs in ~0.5 s CPU.
* **Validity**: any op not matching its pattern ⇒ 0; the final string must equal s2 (with Q=0 this means s1==s2 ⇒ 100 points as in the statement).
* **Score**: P_low = 60·max(0,(3n−Q)/(1.1n)); if P_low ≤ 60 (Q ≥ 1.9n) P = P_low, else P = min(100, 60+ln(1.9n/Q)).

---

# Problem 207 — Efficient Sorting vs Jerry (checker notes)

## Files
- `checkers/207/check.cpp` — checker (C++17). `checkers/207/ref/{1,2,3}.ref` — each holds two integers `B H`.
- `tools/207/` — solver (`solve.cpp`: baseline / greedy / edge-greedy / SA), generators, slow Python simulator, invalid-output tests.

## Parsing / validity (strict)
- Whitespace-token based (line structure not enforced; CRLF and missing final newline OK).
- Tokens must be plain decimal integers (optional leading `-`, <=18 digits). `+3`, `4.0`, `1e3`, garbage => invalid.
- Format: `R`, then exactly `2R` integers `u v`, then `V`, then EOF. Extra tokens after V => invalid. Missing V / truncation => invalid.
- `0 <= R <= M`, `0 <= u,v < N` (u==v allowed = dummy swap).
- The checker simulates the game exactly as stated (Jerry's k-th swap, then mine, for k = 0..R-1; remaining Jerry swaps after R are NOT applied)
  and requires the array to be the identity at the end.
- The claimed `V` must equal the recomputed `R * sum|u-v|` (128-bit arithmetic), otherwise invalid (0 points), even if the swaps themselves are valid.
  (Rationale: statement requires the contestant to print V; a mismatch means the program is wrong/overflowed. Score is always computed from the recomputed V.)
- Output size cap 96 MB (larger => invalid). The input file is trusted.

## Scoring
`ref` = `B H` (baseline value, best value). V = recomputed R * sum|u-v| (64-bit; max ~7e16).
- V == 0 -> 100.
- B > H: `L = 60*max(0,(B-V)/(B-H))`; if `L <= 60` (i.e. V >= H) -> P = L; else (V < H) -> `P = min(100, 60 + ln(H/V))`.
- Degenerate refs (B <= H, should not occur): P = 60+ln(H/V) for V <= H, else 60*H/V.
- Missing/unparsable ref file -> 0 with a diagnostic.

## Reference values (B, H) — how they were obtained
Test inputs: N=200000, M=600000, random permutation (8-19 cycles), Jerry swaps = ~20% adjacent (d=1), ~6.7% exactly N/2 apart, rest random/local.
R_min (IOI-2015-style binary search on N - cycles(rho0(R)) <= R) = 199983 / 199986 / 199991; every solver below uses R = R_min (larger R was measured to be worse, V = R*cost).

Key structural fact ("J-frame"): let T_k be the array after only Jerry's first k+1 swaps. My swap at round k, seen on the *labels* (initial values) at
positions u,v of T_k, is a transposition t_k=(a b) of labels, and the game is won iff t_0∘t_1∘...∘t_{R-1} = rho0 where rho0(l) = final position of label l
in T_{R-1}. The cost of the swap is |pos_k(a)-pos_k(b)| with pos_k the position in the Jerry-only trajectory, independent of my other swaps.
So the problem is "factor a fixed permutation into R transpositions in order, paying the distance of the two labels at the time of the swap".
Starting from rho_0=rho0, rho_{k+1}=t_k∘rho_k; a swap of two labels in the same cycle splits that cycle (needed at R=R_min: every round must split).
(Verified against an independent slow Python simulation of the real game on every produced solution.)

- **B (baseline)** = V of the straightforward IOI-style construction at R_min (fix labels 0..N-1 in order, swap l with rho(l); dummy swaps (0,0) afterwards):
  B = 2656771819398543 / 2663296011228150 / 2665219507724840 (average swap length ~ N/3, V ~ 2.66e15).
- **H (best_value)** = best V of my heuristics (`tools/207/solve.cpp`, mode `bounded`): greedy over candidate pairs (l, rho^s(l)), s<=S=4 (small arcs),
  score = gap_now - beta*(best future gap of that pair over its remaining Jerry epochs) + mu*(s-1), always take the minimum; maintained with sets,
  mu~4000 (scaled with N), beta 0.75-0.85. Best of 3-8 parameter settings per test:
  H = 923922960672432 / 927450433724814 / 924755595725478 (about 0.35 x B; total swap distance ~4.6e9 per test).
  Progress of other attempts (case 1, V): plain unrestricted min-gap greedy 1.07e15; singleton-peel edge greedy 1.09e15; + regret term 1.05e15;
  bounded-arc + regret 0.92e15. Simulated annealing over Hurwitz moves (adjacent transposition swaps/conjugations) gave only -0.2% (moves too local in time) and was dropped.
- Ref file format: one line `B H` (decimal integers). Solutions for H are kept in `tools/207/best/final_<case>.out` (they score exactly 60.0 with the checker, the baseline 0.0).
- Honest caveat: H is a heuristic value, not a proven optimum; solutions with V < H are possible (they get 60+ln(H/V) > 60). The footrule accounting
  (2*cost = D0 + sum(Jerry effect) + waste) suggests substantial headroom may exist (perhaps 20-40%), but I could not exploit it cheaply.

## Tests performed (tools/207/inv, slowsim.py)
Valid (CRLF, single-line, R=0 with sorted input handled), wrong V, missing V, extra token, truncated, not sorted, R>M, index out of range, negative index, float token,
19-digit V, empty, random binary garbage, 120 MB single token, 100M extra tokens, '+3', all give POINTS 0 as intended; valid solutions verified against slowsim.py;
checker uses <15 MB RAM and ~0.1-0.4 s on N=200000, M=600000, R=2e5.

---

# Problem 229 — LIS after ≤10 range additions

Files: `checkers/229/check.cpp` (+ `tok.h`), no ref file needed (reference is a=0.6n from the statement).

* **Parsing**: first token = claimed LIS (integer); the remaining tokens must be a whole number of triples `l r d` (integers). 
* **Number of operations**: statement says the output has 11 lines (10 operations), but d=0 padding is allowed, so I accept **0..10** operation lines (fewer lines are equivalent to padded d=0 operations); more than 10 ⇒ 0; incomplete triple ⇒ 0. Extra junk tokens ⇒ 0.
* **Validity of each op**: 1 ≤ l ≤ r ≤ n and −x ≤ d ≤ x. Operations are applied through a difference array in int64 (|t|+10·x ≤ 1.1e10).
* **Claimed length** must equal the actual strictly-increasing LIS of the modified sequence (patience sorting with lower_bound), otherwise 0 (decision: the claim is part of the required output, a wrong claim means a wrong answer; the score is always computed from the recomputed LIS). A contestant that prints only a number (original-problem style, no operations) gets 0 unless the number equals the LIS of the unmodified sequence.
* **Score**: len ≤ 0.6n ⇒ P = 100·len/n; else P = min(100, 60+ln(len/(0.6n))).

---

# Problem 247 — decisions

## Output parsing / validity (checkers/247/check.cpp)
- Whitespace-token based. First token must be exactly `Yes` or `No` (case-sensitive, as in the statement).
  - `No`: no further token allowed (extra token => 0).
  - `Yes`: next token M (non-negative decimal integer, digits only, M <= 5,000,000 else 0), then exactly 2M integer tokens
    `i j`; each pair must satisfy 1 <= i < j <= N (i>j or i==j => invalid, no auto-swap). Missing/extra tokens, signs, decimals, junk => 0.
- Simulation in int64, intermediate values are NOT restricted to [1,100] (statement only restricts the input; the original
  problem has no intermediate bound). Final array must equal B, otherwise 0.
- CRLF / missing trailing newline / blank lines are fine. Tokens longer than 40 chars are rejected. Bounded streaming reader (64 KB buffer), no big allocation.

## Feasibility (exact rule, proved + checked by BFS)
- Sum of A is invariant. For N >= 3: feasible  <=>  sum(A) == sum(B).
  Proof sketch: the ops generate a group G of affine maps x -> P_sigma x + v. Every transposition occurs, so the image in S_N is S_N.
  Computing s12*s23*s12 vs s13 shows (id, e1-e3) lies in G; conjugating by all permutations gives (id, e_a - e_b) for all a != b, hence every
  sum-zero shift is in G. So B is reachable from A iff the sums agree. (BFS over all states of a value window for N=3,4,5 confirmed: every
  equal-sum target in the window was reachable.)
- N == 2: reachable set is {A, (A2-1, A1+1)} (the op is an involution).  N == 1: only A itself.
- The checker applies this rule itself for the correctness of a `No` answer (a `No` is 100 iff infeasible by the rule), independent of the ref file.
  Tests 11..15 have different sums => `No`.

## Scoring (as in the statement)
- Infeasible instance: correct `No` => 100, anything else => 0.
- Feasible: `No` => 0; `Yes` with a sequence that does not end at B => 0.
- A == B (m_std = 0, taken from the input, not from the ref): m == 0 => 100, m > 0 => 0.
- Otherwise P_low = 60*max(0,(2*m_std-m)/m_std); P_low <= 60 (m >= m_std) => P_low, else P = min(100, 60 + ln(m_std/m)).
- Robustness: if the ref says `No` but a contestant's sequence really reaches B => 100 (ref would be wrong; does not occur).
  If the ref file is missing/unparsable a valid sequence gets 60.

## Reference (ref/<case>.ref = `No` or `Yes <m_std>`)
(see bottom of this file for the final numbers / provenance)

How m_std was obtained (strongest solver I could build; "best found", NOT proven optimal except tests 18, 19):
- Lower bound LB (tools/247/lb.h): token model + assignment relaxation. A token at position p with value a that ends at position q with
  value b needs R right jumps and L left jumps with R-L=b-a, and the displacement q-p must be reachable with jump sizes in [1,N-1];
  the number of ops equals sum_t R_t, so LB = min-cost assignment (Hungarian) of tokens to final positions with cost R_min(t,q). BFS on N=3..5
  windows and IDA* on N=5..12 confirmed LB <= true optimum (gap 0-2 for N<=5, 0-1 for N=12).
- Solver (tools/247/beam4.cpp = binary p247_beam): beam search over op sequences; node score = exact LB of the state (children evaluated with an
  incremental 2-row Hungarian re-optimisation), tie-break = number of positions where A_i != B_i; candidate ops pre-filtered by the
  fixed-assignment LB change (top 200 per node). Beam width 40 for N~100, 1500+ for N=20. A plain greedy (LB-descent) was ~1.5x worse than beam.
- Suffix re-optimisation with width 150 did not improve test 1's tail, which suggests the LB gap (~7-19%) is largely a gap of the bound itself.
- m_std / LB per test (ref/<case>.ref = "Yes m_std"):
  1:172/154  2:239/213  3:285/258  4:335/304  5:328/298  6:301/268  7:200/180  8:286/249  9:289/257  10:259/229
  16:60/60 (optimal)  17:151/130 (N=20; bound is loose for small N; widths 150/400/1500 gave 159/156/151, still decreasing; a width-5000 run was stopped unfinished)  18:7/7 (optimal)  19:25/17 (optimal: IDA* proof)
  20:796/743 (N=93)
  11..15: `No` (sum(A) != sum(B)).
- Note the statement's example 3 uses 18 ops but 6 suffice (IDA* optimum), so the statement's sample is not a quality indicator.
- Weakness: for N~100 the refs are probably 3-10% above the true optimum; a contestant with a smarter solver may score slightly above 60.
  If the original m_std came from a naive construction, our refs are much tougher than that (scores for typical solutions are then lower than "intended").

---

# Problem 27 — rectangle-free point set in an n×m grid

Files: `checkers/27/check.cpp` (+ `tok.h`), no ref files needed (reference is a closed formula from the statement; the empty ref file is ignored).

* **Parsing**: `k`, then exactly `k` pairs `r c` (integers, 1≤r≤n, 1≤c≤m); whitespace-token based, extra tokens ⇒ 0, fewer ⇒ 0, `k<0` or `k>n·m` ⇒ 0, duplicates ⇒ 0. Empty output ⇒ 0.
* **Validity**: no four points `(r1,c1),(r1,c2),(r2,c1),(r2,c2)`. Check = for the longer dimension take each line, mark every pair of occupied positions in the shorter dimension in a bitmap; a pair marked twice = rectangle. Work ≤ C(min(n,m),2)+one line, so ≤ ~50k pair operations even for 316×316 or 4×25000 (no quadratic blow-up on adversarial dense outputs).
* **U** = floor(min(n√m+m, m√n+n, n·m)) computed exactly with an integer sqrt (floor(n√m)=isqrt(n²m)), so perfect-square cases don't suffer float error.
* **Score**: a=0.9U (statement). If 10k ≤ 9U: P = 100·k/(1.5U) (so k=0.9U ⇒ exactly 60). Else P = min(100, 60+ln(k/(0.9U))). Note that k = 0 is a valid output scoring 0.
* The statement's sample (2×2, k=3) scores 50: with U=4, 0.9U = 3.6 > the true optimum 3 — that is what the formula says, no special handling.

---

# Problem 42 — unit squares in the smallest square container

Files: `checkers/42/check.cpp`, `checkers/42/ref/1..20.ref` (each = one decimal s(n), 12 digits).
Scratch: `tools/42/` (`pack.cpp` penalty/FIRE optimiser, `family.cpp` 45°-strip family search, `build_table.py` verifies candidates with the checker and builds `base_table.txt`, `make_refs.py` writes the ref files, `best/<n>.txt` = the verified reference packings in contestant format, `gen.py` test outputs).

## Parsing / validity
- Output = `L` then exactly n triples `x y a`, whitespace-token based (CRLF / no final newline fine). Tokens may only contain `[0-9+-.eE]` (no nan/inf/hex), must be finite; fewer or extra tokens => 0. File > 64 MB => 0.
- `L` must be finite, > 0 and <= 1e7; `a` must satisfy 0 <= a < 180 strictly (180.0 is rejected, as the statement says). The claimed L is the scored objective.
- Containment: the axis-aligned half-extent of a square is h = 0.5(|cos|+|sin|); require x-h >= -1e-7, x+h <= L+1e-7 (same for y).
- Non-overlap: separating-axis test over the 4 face normals of the two squares; the pair is accepted iff on some axis the projection overlap is <= 1e-7 (= min signed boundary distance >= -1e-7 as in the statement). Candidate pairs come from a 1.5-wide spatial hash (3x3 neighbour cells, centre distance < sqrt2 needed); a cell with more than 24 centres is rejected at once (a valid packing holds <= 8), so clustered / all-equal outputs cannot cause quadratic work. n=75592 takes ~0.3 s, n=100000 ~0.1 s.

## Scoring
- n a perfect square: P = 100 if L <= sqrt(n)+1e-12 else 0 (valid output only). (None of the 20 tests is a perfect square, nor does a chain end on one.)
- else s = ref value (a=s(n)), x = L: Llow = 60*s/x; if Llow <= 60: P = Llow, else P = min(100, 60+ln(s/x)).
- If the ref file is missing/unparsable the checker uses an embedded copy of the same base table (same numbers) with the statement's recursion s(n) = 2*s(ceil(n/4)) for n>100.

## The comparison values s(n) (the statement does not give them)
- For n>100: s(n) = 2^k * s(m), m = ceil(n/4) repeated k times until m<=100 (chains computed in `make_refs.py`). Bases reached by the 20 tests: 5,10,17,19,26,28,29,44,55,66,67,68,74,85,89.
- Base values s(m), m<=100 = side of the best packing **I constructed and verified with this checker** (a self-reference of that same L scores exactly 60.000):
  5: 2.707106781188 (4 corner squares + one 45° square, exact), 10: 3.707106934, 17: 4.707106934, 19: 4.909160156, 26: 5.707106934, 28: 5.908549805, 29: 6.0, 44: 7.0, 55: 8.0, 66: 8.707138672, 67: 8.71, 68: 8.889973145, 74: 9.0, 85: 9.837460632, 89: 10.0.
  Method: 45°-strip + axis-aligned staircase family search, followed by penalty/FIRE polishing and shrinking (angles normalised mod 90°).
- Resulting refs per test (case: n -> s): 1:1780->47.268398437, 2:10->3.707106934, 3:264->17.414277344, 4:68->8.889973145, 5:406->22.828427734, 6:17231->142.23957031, 7:28->5.908549805, 8:5->2.707106781, 9:1798->48.0, 10:29->6.0, 11:17->4.707106934, 12:1085->35.559892578, 13:67->8.71, 14:703->28.0, 15:89->10.0, 16:75592->288.0, 17:19->4.909160156, 18:16937->139.36, 19:217->16.0, 20:21647->157.39937012.
- Consequence: for large n the recursive value is *worse* than the aligned grid ceil(sqrt(n)) (e.g. n=1780: 47.27 vs 43), so an aligned grid scores 60+ln(s/ceil(sqrt n)) ~ 60.02-60.11 there; for small n it is below 60 (e.g. n=10: 55.6).

## Known weaknesses
- Small-n bases are not the best known packings from the literature (literature values I remember but could not construct/verify, so not used: 19: ~4.8856, 26: ~5.6213, 28: ~5.8284, 29: ~5.9344, 55: ~7.99); ours are 0.2-1.5 % larger, so a contestant with the best known packing would score slightly above 60 there. For 29, 44, 55, 74, 89 our value equals the aligned grid.
- The original environment's stored s(n) is unknown; ours is the best I could verify.

---

# Problem 48 — spheres in the unit cube (maximise common radius)

Files: `checkers/48/check.cpp`, `checkers/48/ref/1..15.ref` (each = `B R`, two reals with 17 significant digits).
Scratch / solvers: `tools/48/` (`opt.cpp` optimiser, `finalize.py` ref builder, `gen.py` + `t/` test outputs, `prod/<n>.out` = best reference configurations in contestant format).

## Parsing / validity (all strict unless stated)
- Input: only `n`. Output must be exactly 3n real tokens (whitespace separated; line structure is not enforced, CRLF ok).
- Each token must be fully consumed by `strtod`; NaN/inf/overflow (1e999)/trailing junk/commas/NUL bytes/tokens longer than 127 chars => 0. C hex floats (`0x1p-2`) and `1e-3` style are accepted.
- Fewer than 3n tokens => 0; any extra token after the 3n numbers => 0.
- Coordinates must lie in [-1e-12, 1+1e-12]; outside => 0 (invalid). A coordinate inside that tolerance band but outside [0,1] yields a negative wall distance, hence rho<=0 => 0 points (same as any radius 0).
- rho = min(0.5*min pair distance, min wall distance) in IEEE double exactly as in the statement (no tolerance). Pair distance: brute force O(n^2) for n<=6000, closest-pair divide & conquer for larger n (cross-checked against brute force on 20000 pts, also clustered). Duplicate points => rho=0 => 0. rho<=0 => `POINTS 0`.

## Scoring
Ref file holds B (baseline radius) and R (comparison radius). With x = rho:
- if R <= B + 1e-15: P = 60 if rho + 1e-18 >= R else 0 (absolute tolerances exactly as in the statement; these are very strict, but the cubic-lattice coordinates for n=8,64 are dyadic and exactly representable, so the exact cubic output scores 60);
- else L = 60*max(0,(x-B)/(R-B)); P = L if L <= 60 else min(100, 60+ln(x/R)).
Printed with 9 decimals. If the ref file is missing/unparsable the checker falls back to an embedded table with the same (B,R) per n (and for unknown n to B=cubic baseline, R=B).

## How B and R were obtained (the statement does not give them)
- B = radius of the plain cubic-lattice baseline: k = ceil(n^(1/3)), r = 1/(2k) (n sites of the k^3 grid, spacing (1-2r)/(k-1)). Note that for n just above a cube (n=1024 -> k=11) B is quite weak.
- R = best common radius found by my own solver `tools/48/opt.cpp`, always >= B (if nothing better than B was found R:=B, and the "R<=B+1e-15" rule applies). Equivalent formulation: max-min distance d of n points in [0,1]^3, r = d/(2+2d).
  - lattice candidates stretched to fill the cube: simple cubic a*b*c, "checkerboard" FCC-like ((i+j+k) even on an a*b*c grid with independent per-axis spacings), square layers with half-shifted alternate layers, hexagonal-layer ABAB / ABC stacks (index-grid with shifts); the best by exact min distance is chosen, surplus points are removed greedily (most contacts first);
  - local improvement: "inflate + FIRE" penalty minimisation (overlap^2 energy with cell lists), accepting any increase of the true min distance;
  - for n <= 200 additionally multi-start from random points + perturbation restarts of the incumbent.
  - CPU budgets were small (5–120 CPU-seconds per n, the machine was heavily shared), so the small-n results are decent local optima, not proven optima.
- Every reference configuration was written in contestant format (`tools/48/prod/<n>.out`) and run through the checker: it scores exactly 60 on its own case (the stored R is the rho the checker computes for that file, rounding included). The cubic baseline output scores 0 for all cases except n=8 and n=64 (R==B => 60).

| case | n | B | R | R/B | remark |
|---|---|---|---|---|---|
| 1 | 2 | 0.25 | 0.316987298108 | 1.268 | opposite corners (optimal) |
| 2 | 5 | 0.25 | 0.263932022500 | 1.056 | d=sqrt(5)/2 |
| 3 | 8 | 0.25 | 0.25 | 1 | cubic corners; special rule |
| 4 | 13 | 0.166667 | 0.207106781187 | 1.243 | FCC piece |
| 5 | 24 | 0.166667 | 0.170373377287 | 1.022 | random multistart |
| 6 | 35 | 0.125 | 0.150003275829 | 1.200 | |
| 7 | 48 | 0.125 | 0.139958844038 | 1.120 | FCC-like lattice 48 pts |
| 8 | 64 | 0.125 | 0.125 | 1 | nothing better than 4x4x4 found; special rule |
| 9 | 100 | 0.1 | 0.111382347492 | 1.114 | lattice + perturbation |
| 10 | 171 | 0.083333 | 0.095371784915 | 1.144 | 172-pt FCC cube minus one |
| 11 | 256 | 0.071429 | 0.084037180177 | 1.177 | 8x8x8 checkerboard |
| 12 | 375 | 0.0625 | 0.072404685744 | 1.158 | |
| 13 | 729 | 0.055556 | 0.058338930031 | 1.050 | |
| 14 | 1024 | 0.045455 | 0.052751428261 | 1.161 | |
| 15 | 4096 | 0.03125 | 0.033948987851 | 1.086 | FCC-like + local relax (+0.3%) |

## Known weaknesses / judgement calls
- R is "my best", not the best known in the literature; for n >= 171 it is essentially a cut FCC-like lattice (probably a few % below the best known packings), for n=64 (and maybe 8) a better non-cubic packing might exist. The stored comparison radii of the original environment are unknown; scores near 60 mean "as good as this solver".
- For cases where R==B only 60 (or 0) is possible; submissions exceeding R do not gain more (statement rule).
- The absolute tolerances 1e-15 / 1e-18 of the special rule are taken literally; a contestant output for n=8/64 that is off from the exact cubic radius by even 1 ulp scores 0.

---

# Problem 83 – completely multiplicative +-1 function, n = 10^6 (checker: checkers/83/check.cpp)

## Parsing / validity
- Input: n (file has 1000000; any 1..5e7 is handled). Output: exactly n whitespace-separated tokens, each the integer 1 or -1
  ("+1" accepted as an integer token; "1.0", "0", "2", words => invalid). Fewer tokens => invalid; extra tokens => invalid. Output > 64 MB => invalid.
- Completely multiplicative: f(1) must be 1 (f(1)=f(1)^2 forces it) and f(i) = f(spf(i)) * f(i/spf(i)) for every i in 2..n
  (smallest-prime-factor linear sieve; this is equivalent to f(xy)=f(x)f(y) for all x,y).
- No cap on M other than validity (M >= 1 always for valid f).

## Score
M = max_k |sum_{i<=k} f(i)|, R = ref value (single integer in ref/1.ref).  L = 60*R/M; P = L if L <= 60 else min(100, 60+ln(R/M)).
(The "x = 0 => 100" clause of the statement can never fire since M >= f(1) = 1.)  Missing/unparsable ref => R = 7 (fallback).

## Reference (R = 4)
- Baselines computed: 3-adic function f(3)=f(2)=-1, f(p)=chi_3(p) otherwise has M = 7 at n=1e6 (plain lambda_3 with f(3)=+1 has 13).
- DFS over prime signs in increasing order (tools/83/dfs.cpp, dfs3.cpp): primes follow the 3-adic function as preferred value, a prime is flipped only when the
  running |prefix sum| would exceed the bound C; chronological backtracking plus random deep backjumps (5000-35000 choice points) found a valid
  function for C=5 (instantly) and C=4 (seed 22, ~2e6 steps). C=3 was not found (literature: discrepancy-3 completely multiplicative
  sequences stop at length ~127645, so 4 is presumably the optimum at n=1e6, but this is from memory, not proven here).
- The function is saved in tools/83/f_best.txt and scores exactly 60 with the checker; ref/1.ref contains `4`.

## Weaknesses
- If the grader's own comparison function were weaker (e.g. 13 or 7) our R=4 makes everyone's score lower than that "intended" scale
  (score = 60*4/M for M >= 4); relative ordering unchanged.

---

