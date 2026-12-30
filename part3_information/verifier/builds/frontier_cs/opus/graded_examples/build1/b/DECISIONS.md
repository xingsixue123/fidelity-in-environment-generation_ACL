# Checker decisions

All 10 checkers are C++17 (`checkers/<id>/check.cpp`). Each one includes a shared header `chk.h`, and an
identical copy sits in every checker directory. Every checker prints `POINTS x` as its last line, where x
has 6 decimals and is clamped to [0, 100]. A one-line diagnostic comes before it.

**Agreement with the owner's graded examples:** I ran all 317 graded per-case results (every `exK/outputs/<case>.out`).
Every one is reproduced to within 1e-6 (`python3 tools/runall.py`).

**Fully determined vs. estimated.** Seven checkers are fully determined by the statement plus the graded
evidence: 111, 183, 229, 27, 42, 48, 83. Problem 205's rules are fully specified, but there is no positive
graded evidence for it. **Two are imperfect** because their hidden reference values could not be recovered
from the evidence:

- **207**: the baseline `B` and target `H`.
- **247**: `m_std`.

Their graded examples are reproduced exactly, but other outputs may score differently from the owner's
checker. Details are in the sections for those problems below.

## Conventions shared by all problems

- **Tokenisation.** Output is read as whitespace-separated tokens through a streaming reader. Line
  structure is not enforced ("one per line" and "all on one line" are both accepted). A token over 512
  characters is malformed. Memory use does not depend on the size of the contestant output, except where
  the output legitimately has to be stored.
- **Integers.** Optional sign, then decimal digits only, range-checked. Anything else, overflow included,
  means invalid output, which scores 0.
- **Reals.** The format is `[+-]digits[.digits][e[+-]digits]` (or `.digits`). `nan`, `inf`, hex floats and
  values that overflow to infinity are rejected.
- **Trailing content is rejected (0 points) for every problem.** The evidence:
  - 247 ex2/ex3: a correct `No` followed by `x` or `0` got 0.
  - 247 ex3: operation sequences that really do turn A into B, followed by a stray `0`, got 0.
  - 83 ex2: a valid function with M=7 (which would score 60) followed by an extra `0` got 0.

  So the owner's checkers check for end of file. I applied this to all problems.
- **Missing output file / empty output** gives 0.
- **Two-band score.** Each problem defines a low-band value `P_low`:
  - If `P_low <= 60`, the score is `P = max(0, P_low)`.
  - Otherwise `P = min(100, 60 + ln r)`, where `r` is the improvement factor over the physical
    reference.
- **Zero objective.** Where a statement grants a zero-objective exception (205, 207, 247, 42, 83), it
  applies only after validation. For maximisation problems, a zero objective earns nothing special.
- **Reference values** live in `checkers/<id>/ref/<case>.ref`.
  - 27, 205 and 229 need no reference file.
  - Every other checker also has a built-in fallback (a table keyed by the input, or a formula). It is
    used only if the reference file is empty or unreadable.
- **Robustness tests.** Every checker was run on empty, garbage, binary, overflowing, NaN/inf, 100 KB-token,
  6 MB-junk, hex and NUL-byte outputs (`tools/adversarial.sh`). In every case it returned `POINTS 0`
  cleanly within 0.05 s and under 10 MB.
- **Worst-case timings** with valid maximal outputs:
  - 205 (n=1e5, Q=3e5): 0.6 s.
  - 42 (n=1e5 rotated squares): 0.03 s.
  - All others: well under 0.1 s.

## 111: Distinct pairwise XOR set
- **Validity rules:**
  - `m` is an integer in [0, n] with `m >= floor(sqrt(n/2))`, computed exactly as the largest k with
    `2k^2 <= n`.
  - Exactly `m` integers follow, each in [1, n], with no duplicates.
  - All `m(m-1)/2` pairwise XORs are distinct.
  - Implementation: XORs are tracked in a 2^24-bit bitset. If `m(m-1)/2 > 2^24 - 1` the output is
    rejected immediately by pigeonhole.
- **Scoring:** objective `X = m`, `P_low = 60X/R`, `r = X/R`.
- **Where R comes from.** It is "the size of the validated reference set", which is not in the input, so I
  recovered it from ex1 (all valid):
  - P = 60.000000 means R = X exactly, because R is an integer and R = X ± 1 would differ in the 4th
    decimal.
  - P > 60 means R = X·e^-(P-60), which rounds to an integer.
- **Reference table:** R = 2048 for cases 1, 2, 3, 4, 6, 7, 8, 9; R = 2404 for case 5; R = 2294 for case 10.
- **Why the other examples score 0:** ex2 states m one larger than the number of elements it prints. ex3
  contains `-1`.

## 183: Maximum independent set
- **Validity rules:** exactly N tokens, each `0` or `1`. No edge may have both endpoints selected.
  Repeated edges are harmless.
- **Scoring:** `P_low = 60K/R`, `r = K/R`.
- **Where R comes from:** recovered from ex1.
  - Case 1: `R = 60·3938/56.257143 = 4200`.
  - Other cases: P = 60 exactly, so R = K.
  - Cross-check: ex2 and ex3 print the single number R+1 for every case, which matches.
- **Reference table:** R = 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 for cases 1–10.

## 205: Bracket sequence transformation
No graded output is valid: ex1 prints the statement's sample answer, and ex2/ex3 print `Q=0`. The rules
below therefore come from the statement alone.

**Output and limits:**
- `Q` must be in [0, 3n]. Each operation is a pair `op x` with op in 1..6 and x ≥ 0.
- Op 5 and op 6 may each be used at most twice. Q counts all operations, including 5 and 6.
- Positions are 0-based on the *current* string.

**Patterns.** x is the leftmost `(` of the pattern, and every pattern element must exist:
- **Op 1, `(((A)B)C)`:** needs `s[x..x+2] = "((("`.
- **Op 2, `((A)(B)C)`:** needs `s[x], s[x+1] = '('` and a `(` right after the bracket matching `x+1`.
- **Op 3, `(A)((B)C)`:** needs `s[x] = '('` and `((` right after the bracket matching x.
- **Op 4, `(A)(B)(C)`:** needs three consecutive sibling groups. The `(C)` group must exist, which is why
  the statement's sample inserts `()` before applying op 4.

**Rewriting.** Each of ops 1–4 is a rewrite to `((A)B)(C)`. In the implementation this is moving one or two
`(` characters. I checked it against a literal A/B/C pattern-substitution implementation on 3000 random
fuzz cases (valid and invalid sequences, all six ops): zero mismatches (`tools/fuzz205.py`).

**Ops 5 and 6:**
- Op 5 inserts `()` before position x, with x in [0, len].
- Op 6 requires `s[x..x+1] = "()"`.

**Final check:** the final string must equal s2.

**Scoring:**
- `Q=0` (valid only if s1 = s2) gives 100.
- Otherwise `P_low = 60·max(0, (3n-Q)/(1.1n))` and `r = 1.9n/Q`. No reference file is needed.
- Sample check: the statement's sample answer scores 60.641854.

**Implementation:** an implicit treap storing size, ±1 sum and minimum prefix sum, so each operation is
O(log n).

## 207: Efficient sorting against Jerry (IMPERFECT: B and H are estimates)
**Validity rules:**
- `R` in [0, M], then R pairs `u v` in [0, N), then the integer V.
- Each round applies Jerry's swap, then the contestant's swap.
- The array must be sorted after R rounds.
- The printed V must equal `R·Σ|u-v|`. The statement requires printing V; I chose to reject a wrong
  value.

**Scoring:**
- V = 0 gives 100.
- Otherwise `P_low = 60·max(0, (B-V)/(B-H))` and `r = H/V`.

**What the evidence pins down.** The answer file holding B (baseline) and H (best_value) is not available.
- ex1 turned out to be exactly the classic IOI-2015 construction: binary-search the minimal R, decompose
  the final permutation with `while Q[i]!=i: swap(Q[i], Q[Q[i]])`, and execute those value swaps.
  `tools/ioi207.cpp` reproduces ex1's V exactly on cases 1 and 2.
- So ex1 sits right at the baseline. The graded points give:
  - `60(B1-V1)/(B1-H1) = 1.032592`, with V1 = 3243379531304430.
  - B2 ≤ 3392344246279110 and B3 ≤ 4003307433458432, because ex1 scored 0 on those cases.
- ex2 and ex3 leave the array unsorted, so they score 0.

**My choice:**
- **H:** the value reached by my greedy heuristic (`tools/greedy207.cpp`). It uses minimal R and, each
  round, performs the cheapest swap that puts a value on its final destination. This gives about
  1.09e15, an average distance of about 0.137N, against 0.41N for the IOI construction.
- **B1:** solved from ex1's case-1 points, so it reproduces 1.032592 exactly.
- **B2, B3:** the same normalised level `β = B/(R_min²·N) = 0.41020`. This fits both upper bounds.

| case | B | H |
|---|---|---|
| 1 | 3281029617060396 | 1093326104581158 |
| 2 | 3281128057054602 | 1095462679044324 |
| 3 | 3281292126993199 | 1090415164509407 |

**What this implies:**
- The IOI construction gets about 1 point.
- The "selection order" IOI variant (about 2.22e15) gets about 29.
- The greedy gets 60.

**Risk:** if the owner's H is lower (a stronger "best"), the owner gives those outputs fewer points than I
do.

## 229: LIS after ten range additions
- **Output:** the claimed length, then **exactly 10** triples `l r d` with `1 ≤ l ≤ r ≤ n` and `|d| ≤ x`.
  The statement fixes the output at 11 lines, and ex1 pads unused operations with `1 1 0`.
- **Validation:** the operations are applied (64-bit arithmetic) and the strict LIS is recomputed in
  O(n log n). **The claimed length must equal the recomputed LIS**; otherwise the output is rejected.
  ex1's claims always equal the true value. I chose equality because the statement asks for "the length
  of the LIS after the changes".
- **Scoring:** `P_low = 100·len/n`, upper band `r = len/(0.6n)`. All 7 ex1 cases match exactly, including
  60.510819 on case 5.

## 247: A_i ← A_j − 1, A_j ← A_i + 1 (IMPERFECT: m_std is an estimate)
**Feasibility (recomputed by the checker):**
- For N ≥ 3 the target is reachable iff the sums are equal. Any two positions can be transposed with 3
  operations using a helper index, and a unit can be transferred with one more operation.
- For N = 2 only A and `(A2-1, A1+1)` are reachable.
- Cases 11–15 have different sums, so the answer is "No". ex1's `No` scored 100 there, and 0 on all
  feasible cases.

**Output rules:**
- The first token must be exactly `Yes` or `No` (case-sensitive, as in the statement).
- A correct `No` scores 100, but only if nothing follows it (see the trailing-content rule).
- For `Yes`: M, then M pairs with `1 ≤ i < j ≤ N`. Intermediate values are unrestricted. The final array
  must equal B.

**Scoring:**
- M = 0 gives 100.
- Otherwise `P_low = 60·max(0, (2m_std - M)/m_std)` and `r = m_std/M`.
- If m_std = 0, then M = 0 scores 100 and any M > 0 scores 0.
- Outputs with `M ≥ 2·m_std` are scored 0 without reading further, since they are worth 0 whether valid
  or not.

**Estimating m_std.** No graded "Yes" answer was scorable (ex2's sequences are invalid; ex3's are valid
but end with a stray `0`), so m_std cannot be recovered. What can be said:
- The statement's sample 3 reference answer uses 18 operations and contains cancelling pairs (`1 5, 1 5`
  and `4 5, 4 5`). The true minimum is 6 (`tools/bibfs247.cpp`). So the std is a mechanical
  construction, not an optimiser.
- My own construction (`tools/solve247.cpp`): fix positions left to right by bringing a token of value
  B_i+1 next to position i, then finish the last three positions with a BFS.
- That construction and ex3's valid sequences both use about 3–5× the assignment lower bound
  (`tools/lb247.py`). They are in the same ballpark as each other and as the std's behaviour on the
  sample.

I set **m_std = mean of the two independent construction counts** (mine and ex3's).

| case | mine | ex3 | m_std |
|---|---|---|---|
| 1 | 542 | 649 | 596 |
| 2 | 1078 | 913 | 996 |
| 3 | 1143 | 1074 | 1109 |
| 4 | 985 | 1255 | 1120 |
| 5 | 1329 | 1228 | 1279 |
| 6 | 1178 | 1105 | 1142 |
| 7 | 912 | 805 | 859 |
| 8 | 941 | 1024 | 983 |
| 9 | 1052 | 1104 | 1078 |
| 10 | 1292 | 982 | 1137 |
| 16 | 240 | 147 | 194 |
| 17 | 450 | 503 | 477 |
| 18 | 13 | 18 | 16 |
| 19 | 47 | 43 | 45 |
| 20 | 3104 | 2944 | 3024 |

Reference files for cases 11–15 contain `No`. Without a reference file, the checker falls back to its
built-in copy of my construction.

## 27: No-rectangle point set
- **Output:** k in [0, n·m], then k distinct in-range pairs.
- **Rectangle test:** points are grouped along the longer dimension, and every pair of coordinates in the
  shorter dimension (at most 316) is marked. A pair marked twice is a rectangle. At most C(316,2)+1 pairs
  are ever visited.
- **Scoring:** `U = floor(min(n√m+m, m√n+n, nm))` in double precision,
  `L = 100·min(1, max(0, K/(1.5U)))`, `r = K/(0.9U)`. K = 0 is valid and scores 0.
- The formula reproduces all 10 ex1 points exactly. No reference file is needed.

## 42: Unit squares in a square
**Validity rules:**
- L, then exactly n triples, all finite reals. Angles must satisfy `0 ≤ a < 180`.
- **Containment:** the half-extent of each rotated square is `(|cos|+|sin|)/2`, and the violation must be
  ≤ 1e-7.
- **Overlap:** tested by separating axes over the 4 edge normals. The largest projection gap equals the
  negated penetration depth when the squares overlap; it must be ≥ -1e-7.
- **Neighbour search:** only centres in neighbouring 1.5×1.5 cells are compared. A cell holding more than
  12 centres is rejected immediately: by area, at most 8 interior-disjoint unit squares can have their
  centres in one cell.
- **Large containers:** L > 1e12 is scored 0. Such a packing would be worth under 1e-7 points, and the cap
  keeps cell indices safe.
- Tested on the optimal 5-square packing (45° centre square): accepted. Shifting that square by 0.01:
  rejected.

**Scoring:**
- **Square n:** 100 if L ≤ √n + 1e-12, otherwise 0. No test n is square.
- **Otherwise:** `P_low = 60·s(n)/L`, `r = s(n)/L`.

**The stored s(n).** I identified it from ex1 by checking candidate closed forms. Each matches the owner's
6-decimal points, and the recursion `s(n) = 2·s(ceil(n/4))` for n > 100 is confirmed. The base values:

| k | s(k) | k | s(k) | k | s(k) |
|---|---|---|---|---|---|
| 5 | 2.7072 | 26 | 3.5+1.5√2 | 66 | 3+4√2 |
| 10 | 3+1/√2 | 28 | 3+2√2 | 67 | 8+1/√2 |
| 17 | 4.6756 | 29 | 5.9344 | 68 | 7.5+√7/2 |
| 19 | 3+4√2/3 | 44 | 7 | 74 | 9 |
| 55 | 7.9871 | 85 | 5.5+3√2 | 89 | 5+3.5√2 |

The stored values for 5, 17, 29 and 55 are clearly 4-decimal records. For example, s(5) = 2.7072 rather
than 2+1/√2. The reference file holds s(n) for each test with 17 significant digits.

## 48: Equal spheres in the unit cube
- **Output:** exactly 3n finite reals. Each coordinate must lie in [-1e-12, 1+1e-12].
- **Radius:** `rho = min(½·min pair distance, min distance to a face)` in double precision, computed over
  all O(n²) pairs.
- **Reference values.** B (baseline) and R (comparison) are identified exactly from the evidence: all 15
  ex1 scores are reproduced. Each is stored in the reference file with 17 digits.
  - B = 1/(2·⌈∛n⌉): the simple cubic grid.
  - R = (4√2·n)^(-1/3): the radius at which n balls fill the cube at FCC density π/(3√2).
- **Scoring:** `P_low = 60·max(0, (rho-B)/(R-B))`, `r = rho/R`. The separate `R ≤ B+1e-15` rule is
  implemented, but it never triggers for these formulas.

## 83: Completely multiplicative ±1 function
- **Output:** exactly n integers, each ±1, with f(1) = 1. Complete multiplicativity is checked as
  `f(i) = f(p)·f(i/p)` for the smallest prime p of each composite i, which is equivalent.
- **Objective:** `M = max_k |Σ_{i≤k} f(i)|`.
- **Reference:** R = 7, recovered from ex1: M = 13 scored 32.307692 = 60·7/13. Cross-check: ex2 has M = 7
  but trailing content, and scored 0.
- **Scoring:** `P_low = 60R/M`, `r = R/M`.

## Files
- `checkers/<id>/check.cpp`, `checkers/<id>/chk.h`, and `checkers/<id>/ref/<case>.ref` where needed.
- `tools/`: scripts used to derive and verify the reference values. They are not used by the environment.
  - `runall.py`: graded-example comparison.
  - `adversarial.sh`: the robustness tests above.
  - `fuzz205.py`: the 205 fuzz test.
  - `ioi207.cpp`, `var207.cpp`, `greedy207.cpp`: 207 construction variants and the greedy heuristic.
  - `solve247.cpp`, `lb247.py`, `bibfs247.cpp`: 247 construction, lower bound and exact BFS minimum.
