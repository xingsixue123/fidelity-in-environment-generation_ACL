# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`). They share the header `chk.h`, which is copied into every
checker directory; the master copy is `common/chk.h`. Each checker prints a short diagnostic line and then
`POINTS x` as its last line.

**Agreement with the owner's graded examples:** for all 317 graded test cases (3 examples × all cases × 10
problems) my points match the owner's to within 1e-6 (`tools/run_graded.py`). On top of that:
- `tools/fuzz/crosscheck.py` compares nine checkers with independent brute-force Python re-implementations on
  thousands of random small instances, mixing valid and invalid outputs.
- `tools/fuzz/fuzz205.py` compares the 205 simulator with a brute force that enumerates every A/B/C
  decomposition of the patterns.
- `tools/fuzz/geom42.py` compares the 42 overlap test with polygon-clipping overlap areas.
- `tools/fuzz/adversarial.py` feeds every checker empty, binary, NaN/inf, huge-integer, 3 MB-token and
  multi-MB outputs, plus a missing output file and an empty ref.

Worst observed checker time is under 0.3 s.

## Rules shared by all checkers

- **Tokenizing.** Output is read as whitespace-separated tokens (space, tab, CR, LF, VT, FF), like testlib's
  non-strict mode. Line structure is not enforced, so a missing final newline or extra blank lines are fine. Any
  other byte (NUL, binary) is part of a token and makes it malformed.
- **Integers.** An optional `-` followed by digits, and the value must fit in int64. Leading zeros are accepted.
  `+5`, `1.0` and `1e3` are rejected as integers.
- **Reals.** Parsed with `strtod`, but only the characters `[0-9+-.eE]` are allowed, the whole token must be
  consumed, and the result must be finite. So `nan`, `inf` and hex floats are rejected.
- **Extra output is invalid (0 points).** Any non-whitespace after the expected output scores 0. This follows
  the owner's grading:
  - 247/ex3 is a correct operation sequence followed by a `0` and got 0.
  - 247/ex2 and ex3 print `No` followed by `x` or `0` on the cases whose answer is "No", and got 0.
  - 83/ex2 (a valid function plus `0`) and 83/ex3 (the function printed twice) got 0.
- **Malformed, short or missing output, and failed constraints** all score 0.
- **Score bands.** Every checker uses the statement's lower-band formula, switches to `min(100, 60+ln r)` when
  the lower band exceeds 60, and applies the stated zero-objective rules. Points are clamped to [0, 100].

---

## 111 – Distinct pairwise XOR set
- **Validity.** `m`, then exactly `m` integers that are distinct, lie in [1, n], and have pairwise-distinct XORs
  (checked with a 2^24-bit bitset). Sets that cannot fit by pigeonhole (more than 2^k−1 pairs) and sets with
  `m > n` are rejected before anything else is read.
- **Decision: `m ≥ floor(sqrt(n/2))` is enforced as a feasibility condition** (statement condition 2; "invalid
  output receives zero"). A smaller valid set scores 0 rather than `60·m/R`. The graded data cannot tell these
  two readings apart, so this is a judgment call.
- **Reference `R` (ref file):** 2048 for cases 1–4 and 6–9, 2404 for case 5, 2294 for case 10.
  - ex1's 60.000488, 60.000416 and 60.000436 are exactly `60+ln((R+1)/R)` for these values.
  - Exactly 60 elsewhere means `X = R`.
  - ex2/ex3 are corrupted copies of a reference set with exactly these sizes.

## 183 – Maximum independent set
- **Validity.** Exactly N tokens, each `0` or `1`, and no edge with both ends selected. Duplicate edges are
  harmless.
- **Reference `R` (ref file):** 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
  - Case 1 follows from `56.257143 = 60·3938/R`.
  - The other cases are ex1's set sizes, which scored exactly 60 (ex2/ex3 print R+1 as a single number).
- **Score.** `60·K/R`, or the log band when K > R.

## 205 – Bracket sequence transformation
- **Simulation.** The string lives in an implicit treap with sum and min-prefix, so finding a matching bracket
  costs O(log n). Each operation is at most two moves of a single `(`:
  - op1: move `x+2` to `match(x+1)`
  - op2: move `a+1` to `match(a+1)`, where `a = match(x+1)`
  - op4: move `a+1` to `x+1`, where `a = match(x)`
  - op3: the op4 move, then move `a+2` to `match(a+2)`

  This agrees with a literal brute-force pattern matcher on 1,000 random cases.
- **Pattern requirements.** `x` is the index of the pattern's first `(` (0-based):
  - op1 needs `(((` at x.
  - op2 needs `((` at x and a `(` right after `match(x+1)`.
  - op3 needs `(` at x and `((` right after `match(x)`.
  - op4 needs `(` at x, a `(` after `match(x)`, and a `(` after the match of that one.
- **Ops 5 and 6.** Op5 inserts `()` before index x, with 0 ≤ x ≤ current length. Op6 needs `()` at x, x+1. Each
  may be used at most twice; a third use is invalid. Intermediate lengths may differ from 2n.
- **Other constraints.** `Q > 3n` or `Q < 0` is invalid, and the final string must equal s2. `Q = 0` is valid
  only if s1 = s2, and then scores 100.
- **Score.** `P_low = 60·max(0,(3n−Q)/(1.1n))`; the upper band uses `a = 1.9n`. No ref file is needed. The graded
  outputs were all invalid (the sample's operations, or `0`), so correctness rests on the fuzzing.

## 207 – Efficient sorting (V = R · Σ|u−v|) — imperfect: reference values are estimated
- **Validity.**
  - 0 ≤ R ≤ M, followed by exactly R swaps with indices in [0, N).
  - Jerry's swap is applied before the player's swap in each round, and the array must be sorted at the end.
- **Decision: the printed last-line `V` must equal `R·Σ|u−v|` exactly, otherwise 0.** In all graded outputs the
  printed V matched the true value.
- **V = 0 scores 100.**
- **Reference `B H` (ref file).** The answer file was not provided, so these values are estimated. The evidence:
  - ex1 is exactly the textbook IOI-2015 construction with minimal R; I reproduced its V on cases 1 and 2. It
    scored 1.032592 on case 1 and 0 on cases 2–3.
  - That gives `60(B₁−V₁)/(B₁−H₁) = 1.032592`, `B₂ ≤ 3.3923e15` and `B₃ ≤ 4.0033e15`.
  - I tested several natural baselines (IOI cycle orders, R = N, other R values). None satisfies all three
    constraints, so B is not reproducible.

  What I chose:
  - I wrote a greedy solver (`tools/ref_gen/greedy207.cpp`): minimal R, and each round the cheapest swap that
    puts some value into its final-frame destination. It reaches V ≈ 1.093e15 on all three cases.
  - Plugging the greedy's H into the case-1 equation gives B/H = 3.00096. So I adopted **B = 3H**, with
    `H₁ = V_ex1/(3 − 2·1.032592/60) = 1093674505377665`. This is within 0.03% of the greedy value and reproduces
    1.032592 exactly.
  - For H₂ and H₃ I used the greedy values times the same 1.00032 factor.
- **Risk.** If the owner's best_value comes from a much weaker solver (≈2.2e15) or a much stronger one,
  mid-band scores here will differ. Submissions near the textbook baseline, invalid ones, and ones beating H are
  affected little.

## 229 – LIS after ten range additions
- **Validity.** Exactly 31 integers: the length, then 10 triples `l r d` with `1 ≤ l ≤ r ≤ n` and `|d| ≤ x`.
  "The output should contain 11 lines", so fewer than 10 operations is invalid; `d = 0` can pad.
- **Decision: the claimed length must equal the actual strict LIS of the modified sequence (int64 arithmetic);
  otherwise 0.** In every graded output the claim equalled the actual LIS, so the data cannot distinguish this
  from scoring the actual LIS directly.
- **Score.** `100·len/n`, or `60+ln(len/(0.6n))` above 60. This reproduces the owner's 60.510819 on case 5.

## 247 – A_i ← A_j−1, A_j ← A_i+1
- **Ref file:** `No` or `Yes m_std`.
  - Cases 11–15 have different sums of A and B, so the answer is No; ex1's `No` scored 100 there.
  - All other cases are feasible: ex3's sequence reaches B.
- **m_std = the operation count of ex3** (649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, 147, 503, 18,
  43, 2944).
  - ex3 is a valid sequence plus a stray `0`, and ex2 is the same sequence with corrupted operations.
  - In 111 and 83 the ex2/ex3 outputs are corrupted copies of the reference whose objective equals the stored
    reference exactly. That suggests ex3 here is the reference output, but it is still an inference.
- **Tokens and operations.**
  - The first token must be exactly `Yes` or `No` (case-sensitive).
  - Each operation needs `1 ≤ i < j ≤ N`.
  - Intermediate values may leave [1, 100]; the statement sets no bound.
  - The final sequence must equal B.
- **Scoring rules.**
  - A correct `No` scores 100. `No` on a feasible case or `Yes` on an infeasible one scores 0.
  - `M ≥ 2·m_std` scores 0 straight away, since its score is 0 anyway; this also bounds the work.
  - `M = 0` (only possible when A = B) scores 100.
  - The m_std = 0 rule is implemented: a positive count scores 0.

## 27 – Rectangle-free point set
- **Validity.** `0 ≤ k ≤ n·m`, k distinct in-range points, and no axis-parallel rectangle.
- **Rectangle test.** Points are grouped along the larger dimension, and pairs of coordinates along the smaller
  one (at most 316) are marked. A repeated pair means a rectangle. The work is bounded by C(316,2) before the
  first repeat.
- **Score.** U = floor(min(n√m+m, m√n+n, nm)) in double precision. Reproduces all graded points; k = 0 scores 0.

## 42 – Unit squares in a square
- **Validity.**
  - L must be finite and > 0, followed by exactly n triples.
  - Angles must satisfy `0 ≤ a < 180` strictly.
  - Containment: the maximum outward violation of each square (half-extent `(|cos|+|sin|)/2`) must be ≤ 1e-7.
  - Overlap: the separating-axis test over the 4 edge normals gives the penetration depth, which for convex
    polygons equals the negated minimum signed boundary distance. Depth > 1e-7 means overlap and is rejected;
    touching is fine.
  - Neighbour search uses a spatial hash with cell size 1.5 (> √2). A cell holding more than 12 centres is
    rejected immediately: by an area argument such squares must overlap.
- **Score.** x is the claimed L. L > 1e12 scores 0 (the true score would be below 1e-7). The perfect-square-n
  rule (100 iff L ≤ √n + 1e-12) is implemented, though no test n is a perfect square.
- **s(n) (ref file)** was recovered from ex1's points, which are integer-grid baseline outputs. It uses
  s(n) = 2·s(⌈n/4⌉) for n > 100, as the statement says. Table values that reproduce all 20 points to 1e-6:
  - closed forms: s(10)=3+1/√2, s(19)=3+4√2/3, s(26)=7/2+3√2/2, s(28)=3+2√2, s(66)=3+4√2, s(67)=8+1/√2,
    s(68)=15/2+√7/2, s(85)=11/2+3√2, s(89)=5+7√2/2, s(44)=7, s(74)=9
  - four-decimal values: s(5)=2.7072, s(17)=4.6756, s(29)=5.9344, s(55)=7.9871

  Where they differ, the alternative precision (exact value versus 4 decimals) does not reproduce the owner's
  points, so these are the owner's values.

## 48 – Spheres in the unit cube
- **Validity.** Exactly 3n finite reals, each in [−1e-12, 1+1e-12]. Then `ρ = min(½·min pairwise distance,
  min distance to a face)`, computed in O(n²) double precision.
- **B and R are computed from n** (a ref file `B R`, if present, would override them):
  - `B = 1/(2⌈∛n⌉)`, the cubic-grid radius (integer ceiling cube root).
  - `R = (4√2·n)^(-1/3)`, the radius at which n spheres fill the unit cube at FCC density π/(3√2).

  This was found from the graded data: R = 0.44545 for n = 2 (impossible as a real packing radius), and density
  0.7405 for n = 171, 729 and 4096. It reproduces all 44 graded points, including 0 for exact grid outputs.
- **Score.** The `R ≤ B+1e-15` rule (60 iff ρ+1e-18 ≥ R) is implemented but never triggers, since R > 1.12·B
  for every n.

## 83 – Completely multiplicative ±1 function
- **Validity.** Exactly n tokens, each literally `1` or `-1`. f(1) must be 1, and `f(i) = f(p)·f(i/p)` must hold
  for the smallest prime factor p of every i (linear sieve).
- **Reference R = 7 (ref file).** ex1 has M = 13 and scored `32.307692 = 60·7/13`. ex2/ex3 contain a valid
  M = 7 function plus junk.
- **Score.** `60R/M`, or `60+ln(R/M)` if M < R.

---

## Status / imperfect parts
- **207:** B and H are estimates (see above); every other checker's reference values are derived exactly from
  the graded data or the statement.
- **247:** m_std is inferred from ex3. The pattern across problems makes this likely, but it is not proven.
- **Judgment calls the graded data could not settle:** 111's size floor, 229's claim equality, and 207's printed
  V equality. Each follows the most literal reading of the statement.

## Tools (not needed at grading time)
- `tools/run_graded.py`: builds the checkers and compares them with the owner's grades.
- `tools/fuzz/`: the cross-checks, the 205 fuzzer, the 42 geometry test, and the adversarial inputs.
- `tools/ref_gen/`: the scripts and solvers used to derive ref values (247 m_std, 42 s(n), the 207 greedy and
  baselines, the 48 analysis).
