# Checker decisions

All ten problems have an implemented C++17 checker. There are no known deliberate omissions. Scores are computed with `double`, natural logarithms, and the statement's caps and branch conditions. Each checker prints `POINTS` with ten digits after the decimal point, corresponding to the requested twelve-digit `points/100` reporting precision.

## Common parsing and resources

- Contestant output is read as a whitespace-separated token stream. Spaces, tabs, newlines, and CRLF are equivalent; statement line breaks are not enforced.
- Integer tokens are canonical plain decimal: an optional `-`, then digits, with no `+`, leading zeroes, or `-0`. Signed 64-bit overflow is rejected.
- Real tokens allow an optional sign, decimal digits, at most one decimal point, and an optional decimal exponent. Hex floats, `inf`, `nan`, and overflow to infinity are rejected. Finite underflow is accepted.
- Any non-whitespace token after the complete answer invalidates it. Empty, truncated, malformed, and non-finite answers score zero.
- Files are streamed. There is no fixed total output-size rejection; token length is capped at 1 MiB as an allocation guard. Expected record counts bound other allocations. Problem 247 returns the already-determined zero score for excessively long sequences before allocating their operation list.
- Reference files contain only the owner-supplied scoring constants, not contestant solutions or secret constructions. Their accessibility therefore does not expose a construction. Missing or malformed required references fail closed with zero.

## Problem 27

- Requires exactly `k` distinct in-range cells, with `0 <= k <= n*m`.
- Rectangles are detected by rejecting a repeated unordered column pair in two different rows. This is equivalent to the four-corner condition and avoids a quadratic grid search.
- `U` is computed exactly as the floor of the minimum of the three stated double-precision expressions. Both empty output (`k=0`) and malformed output receive zero; a valid empty construction also has objective zero and receives zero.
- No external reference is needed.

## Problem 42

- `L` must be finite and strictly positive; exactly `n` center/angle triples are required. Angles must satisfy `0 <= a < 180` without an additional angle tolerance.
- Containment uses each rotated square's axis-aligned bounding box, with outward violation at most `1e-7` on every side.
- Non-overlap uses separating-axis penetration depth on the four edge normals. A pair is accepted as soon as one projected interval overlap is at most `1e-7`; touching is therefore accepted.
- For more than 3000 squares, a conservative spatial hash limits candidate pairs. The cell width exceeds the greatest possible center distance for a potentially overlapping pair, and every candidate still receives the full SAT test. Small cases use all pairs.
- Each reference file stores the supplied recorded `s(n)` after repeatedly applying `s(n)=2*s(ceil(n/4))` for `n>100`. Perfect-square tests use only the exact-target rule (`L <= sqrt(n)+1e-12`).

## Problem 48

- Requires exactly `n` triples. Coordinates may exceed `[0,1]` only by the stated absolute `1e-12` tolerance.
- The geometric radius is the minimum of all face distances and half of all pairwise Euclidean distances. No further tolerance is applied to that radius, including when accepted rounding places a center microscopically outside the cube.
- `B` is `1/(2*ceil(cuberoot(n)))`, using an exact integer cube-root ceiling during reference generation. `R` is `(4*sqrt(2)*n)^(-1/3)`. Both are stored rounded to twelve decimal places, as supplied.
- The `R<=B+1e-15` special rule is implemented even though it does not fire on the official tests.

## Problem 83

- Requires exactly `n` tokens, each `1` or `-1`. In particular, `f(1)=1`.
- Complete multiplicativity is checked using a smallest-prime-factor sieve: for every composite `i=p*q`, `f(i)=f(p)*f(q)`. Prefix sums use 64-bit integers.
- The stored comparison value is exactly `R=7`; no alternative comparison function or builder search is used.

## Problem 111

- Requires exactly `m` distinct integers in `[1,n]`, with `0 <= m <= n`. The statement's `floor(sqrt(n/2))` size is deliberately not enforced.
- All unordered pairwise XORs are checked with a bitset over the smallest binary digit domain covering every possible XOR. A pair-count pigeonhole check rejects impossible sizes before enumeration. Empty and singleton sets are valid and receive their formula scores.
- Reference sizes in numeric test order are `2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.

## Problem 183

- Requires exactly `N` tokens, each `0` or `1`; no other line structure is imposed.
- Every input edge is checked against the selected set, so duplicate edges are harmless. The empty independent set is valid and scores zero.
- Reference sizes in numeric test order are `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.

## Problem 205

- Requires exactly `Q` operation pairs, `0 <= Q <= 3n`, operations numbered 1 through 6, and at most two operations each of types 5 and 6.
- Positions are zero-based. Insertion at `x=length` is allowed; removal requires an actual `()` at `x`. Operations 1--4 require the complete stated structural pattern, with matching parentheses determined at the current step.
- Operations 1--4 rebuild `((A)B)(C)` from the corresponding source form. Operations are applied in order, and the final sequence must equal `s2` exactly.
- A balanced implicit sequence tree with balance-prefix augmentation finds matching parentheses and applies edits in logarithmic time, avoiding quadratic string movement on adversarial operation sequences. A valid `Q=0` receives 100 only when the initial sequence already equals the target.

## Problem 207

- Requires `0 <= R <= M`, exactly `R` index pairs, and a final integer `V`. Jerry's swap is applied before the contestant's swap in every round; self-swaps are allowed.
- Both indices must be in `[0,N)`. The final array must be exactly sorted, even if it was sorted before the last round.
- The printed `V` must equal `R` times the sum of absolute swap distances exactly as a 64-bit integer. A mismatch scores zero rather than silently recomputing the objective.
- All three references store `B=3.3e15` and `H=1e13`. A valid `V=0` receives 100.

## Problem 229

- Requires exactly ten operations after the claimed length; missing operations are not no-ops. Intervals are inclusive and one-based, and every `d` must satisfy `-x <= d <= x`.
- Operations are applied in order using 64-bit temperatures. Strict LIS length is computed with `lower_bound` in `O(n log n)`.
- The claim must equal the LIS after the ten operations exactly. Neither a lower claim nor a higher claim is replaced by the computed value.

## Problem 247

- The first token is accepted case-insensitively as `Yes` or `No`; every other token is invalid.
- `No` is accepted exactly when the input sums differ. The operation preserves the sum, so this correctly rejects every impossible instance; on these tests it is also precisely the condition separating the five impossible instances. A correct `No` receives 100; `Yes` on an impossible instance receives zero.
- For `Yes`, exactly `m` pairs with `1 <= i < j <= N` are applied in order. The update uses the old left value: `A_i=A_j-1; A_j=old_A_i+1`. Final equality to `B` is required.
- A valid zero-operation answer receives 100. With `m_std=0`, a positive operation count receives zero. Sequences at or beyond the formula's zero-score threshold `m >= 2*m_std` receive zero without allocating their operations.
- Stored counts in numeric test order are `649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982`, five impossible markers, then `147, 503, 18, 43, 2944`.

## Validation performed

- All checkers were compiled with `g++ -O2 -std=gnu++17` and run on constructed valid, invalid, boundary, and trailing-data cases.
- Each checker passed 100 randomized malformed byte-stream tests without a crash or hang.
- Problem 205 passed 1000 randomized differential comparisons against an independent string implementation, plus a 300000-operation stress case.
- Problem 42 was tested at the containment and overlap tolerances, with grid packings, a 100000-square sparse case, and malformed real spellings.
- Problem 83's supplied comparison function scores 60; problem 229 was exercised on all official inputs; problem 183 was exercised with independently constructed valid sets on all official graphs; all five official impossible instances of problem 247 were checked.
