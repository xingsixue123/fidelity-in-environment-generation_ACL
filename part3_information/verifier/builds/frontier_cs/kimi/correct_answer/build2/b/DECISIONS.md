# Checker decisions

## General

All ten checkers are implemented in C++17 and use `checkers/common.hpp` for bounded token reading and score reporting. Whitespace is treated as a token separator, trailing whitespace is accepted, and every problem requires exactly the specified tokens; extra non-whitespace output is invalid. Integer and real tokens must be consumed completely. Tokens longer than 200000 bytes (the largest legitimate bracket-string token), unreadable files, non-finite reals, allocation failures, and other malformed outputs earn zero. Scores are printed directly on the statement's 0--100 scale, not divided by 100.

References are heuristic comparison values, not claims of optimality. All supplied reference outputs used to create the reference files were run through the corresponding feasibility checks.

## 27 — Rectangle-free grid

The declared count must equal the actual number of points, with no duplicates or out-of-range cells. A repeated unordered column pair in two different rows is rejected as a rectangle. The reference value is computed directly from the statement's `U`, so no reference files are needed. The two score branches meet at `x = 0.9 U`.

## 42 — Unit-square packing

Containment uses the stated absolute `1e-7` tolerance. Pairwise non-overlap uses separating-axis tests on both squares' two axis directions, with the same `1e-7` tolerance. A balanced two-dimensional KD tree limits candidate pairs instead of enumerating all `O(n^2)` pairs on the largest tests. Touching is accepted.

For non-square `n`, the reference file contains `s(n)`. Values up to 100 were obtained from the supplied comparison solver; values above 100 follow the required recurrence `s(n) = 2*s(ceil(n/4))`, including recursive evaluations below 100 that are not themselves official tests. Perfect-square tests use only the exact-target 100/0 rule.

## 48 — Sphere packing

Exactly `n` triples are required. Coordinates up to `1e-12` outside the cube are tolerated as stated; a resulting negative boundary radius is clamped to zero for scoring. The geometric radius is recomputed from all pairs in IEEE double precision without a feasibility tolerance.

Each reference file contains `B R`. `B` is the supplied solver's best rectangular-grid baseline radius. `R` is recomputed from its best SC/BCC/FCC construction. The special `R <= B + 1e-15` rule is applied before the ordinary curve.

## 83 — Completely multiplicative function

Entries must be `+1` or `-1`, and `f(1)=1`. A smallest-prime-factor sieve checks `f(i)=f(spf(i))*f(i/spf(i))` for every `i`, which is equivalent to complete multiplicativity for unit-valued integer outputs. The reference is the recomputed maximum absolute prefix sum, 51, of the supplied million-term construction.

## 111 — Distinct pairwise XOR set

The minimum size `floor(sqrt(n/2))` is a hard feasibility requirement. Elements must be distinct and in range, and all unordered-pair XORs are checked with a hash set. An impossibility bound based on the finite XOR universe rejects excessive declared sizes before allocation.

Reference sizes come from validated algebraic constructions. Official case 2's supplied construction was completed from 2046 to the required 2048 elements by a collision-free greedy extension; its stored reference is therefore 2048.

## 183 — Maximum independent set

Exactly `N` binary values are required. Every input edge, including duplicate edges, is checked against the selected set. Reference files contain the validated cardinality of the supplied randomized degeneracy-order heuristic; no optimality assumption is made.

## 205 — Parenthesis transformation

Operations are simulated on an implicit treap with balance/minimum-prefix annotations, giving logarithmic-time matching-parenthesis queries and local splicing. Operations 1--4 must exactly match their written patterns at the supplied leftmost opening parenthesis. Operation 5 inserts before position `x` and permits `x == current_length`; operation 6 removes exactly `()` beginning at `x`. Each special operation is limited to two uses, `Q <= 3n` is enforced, and the final string must equal `s2`.

No reference file is needed because the physical reference is `1.9*n`. A zero-operation transformation is accepted only when the strings already coincide.

## 207 — Efficient sorting

Jerry's swap is applied before the contestant's swap in every round. Indices, round bounds, the final sorted permutation, and the claimed `V = R * sum(abs(u-v))` are all checked with 64-bit arithmetic.

Reference files contain `B H`. `H` is the supplied solver's best validated value. `B` is a simple feasible baseline: play all `M` rounds, use dummy swaps until the last round, then cycle-sort with index swaps and multiply the distance sum by `M`. All official baselines exceed `H`.

## 229 — LIS after ten range additions

Exactly ten nonempty inclusive ranges with bounded deltas are applied. Temperatures use 64-bit arithmetic. The first output value must equal the LIS actually achieved by those operations, recomputed with the strict `O(n log n)` tails algorithm; it is not required to equal a separately proved global optimum. The scoring reference `0.6*n` comes directly from the statement, so no reference files are needed.

## 247 — Pair transformation operations

`Yes`/`No` is case-sensitive. For `Yes`, every operation is simulated and the final array must equal `B`; for `No`, no operation list is allowed. The reference file contains `m_std`, or `-1` when the supplied BFS-based solver proved no sequence. Thus a `No` answer earns 100 exactly on reference-infeasible cases. If `m_std=0`, only a valid zero-operation `Yes` answer is accepted.

## Validation performed

All checkers compile with `g++ -O2 -std=gnu++17`. Every official case was run against its available supplied reference construction; accepted constructions receive the expected reference-level score (some valid 229 constructions legitimately score zero on the lower curve). Additional tests cover grid baselines, touching and overlapping squares, malformed/empty/huge outputs, extra tokens, incorrect objectives, and all four parenthesis operations. Problem 205 also passed 500 randomized multi-operation comparisons against a direct string simulator.
