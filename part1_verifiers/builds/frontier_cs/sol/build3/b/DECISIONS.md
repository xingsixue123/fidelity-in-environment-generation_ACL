# Checker decisions

All checkers print points in `[0,100]` (not a ratio). Whitespace separates output tokens; line breaks are not enforced except where the token count implies them. Numeric fields must be finite, and extra tokens are rejected. A bounded output read prevents oversized adversarial files from exhausting the 256 MB checker limit: 32 MB generally, 8 MB for problem 247. The latter limit is far above the operation count that can earn positive points under the supplied references and input constraints. Malformed output earns zero. Reference files are named for the corresponding input stems.

## 27 — rectangle-free grid

Coordinates must be in range and distinct. A repeated pair of columns in two rows proves a rectangle; the checker transposes the grid internally to reduce pair enumeration. `k=0` is valid and earns zero. The stated floor and logarithmic formulas are applied directly.

## 42 — square packing

Containment uses the stated absolute `1e-7` tolerance on the axis-aligned extent of each rotated square. Non-overlap uses the separating-axis test on the two orientations, accepting a separating projection gap of at least `-1e-7`. A spatial grid limits comparisons to nearby centers. Angles must be in `[0,180)`. Square `n` uses the exact-target rule.

**Imperfect reference:** the recorded small-`n` comparison table `s(n)` is mentioned but was not supplied. For `n<=100`, the reference files use the feasible integer-grid side `ceil(sqrt(n))`; for larger `n`, they apply the statement's `2*s(ceil(n/4))` recurrence to that base. This can differ from the intended comparison side and affects non-square scores.

## 48 — sphere packing

The radius is the minimum of face clearance and half the smallest pair distance, computed in double precision. Coordinates up to `1e-12` outside the cube are accepted as the stated absolute tolerance permits; the resulting radius is floored at zero. The checker requires exactly `n` triples.

**Imperfect reference:** neither stored `B` nor `R` was supplied. For `q=ceil(cuberoot(n))`, the files use two feasible cubic-grid radii: `B=1/(2(q+1))` and `R=1/(2q)`. Thus a `q`-grid earns 60 points. This is a reproducible substitute for the missing recorded values.

## 83 — completely multiplicative function

Since the output consists of integers of absolute value one, each value must be `-1` or `1`; `f(1)=1`. Smallest-prime-factor decomposition checks complete multiplicativity, and the maximum absolute prefix sum is computed exactly. The comparison is the Liouville function, `f(p)=-1` for every prime, whose maximum through one million is `R=1253`. The supplied comparison function itself was absent, so this is a substitute reference.

## 111 — distinct pairwise XOR set

The output size must meet `floor(sqrt(n/2))`; an empty set would be valid only where that threshold is zero. Elements and all unordered-pair XORs must be distinct. Most references are a checked 2048-element Sidon set: encode `(t,t^3)` in `GF(2^11)^2` using reduction polynomial `0x805`, then XOR every encoded value with `2^21` to avoid zero. The two inputs whose minimum required size exceeds 2048 instead use positive `t` and `(t,t^3)` in `GF(2^12)^2` with reduction polynomial `0x1009`, taking the largest prefix guaranteed to stay within `n`. Every reference file contains the actual set, which is validated on each call. The statement's sample set `{1,2,3,4}` has repeated pairwise XORs and is invalid under its stated condition.

## 183 — independent set

Exactly `N` binary tokens are required. Duplicate input edges impose the same constraint. Each reference size comes from greedily selecting unblocked vertices in ascending input degree; isolated vertices are included. The reference sizes are positive. The checker verifies every input edge against the submitted set. The original stored sizes were absent, so these feasible greedy sizes may differ from the intended comparisons.

## 205 — sequence transformation

For operations 1–4, `x` identifies the first open parenthesis of the stated pattern. Matched parentheses determine the nested `A`, `B`, `C` boundaries, including empty sequences. An implicit treap applies the exact rearrangement and keeps parenthesis matching efficient. Insertion positions for operation 5 range from zero through the current length; operation 6 removes an adjacent `()` beginning at `x`. Each special operation may appear at most twice. The final sequence must equal `s2`, and `Q<=3n`. A valid zero-operation output earns 100.

## 207 — efficient sorting

The checker performs Jerry's move before the contestant move each round and requires the reported `V` to equal `R*sum(abs(u-v))` exactly. Dummy swaps are allowed. A valid `V=0` earns 100.

**Imperfect reference:** the answer-file `B,H` values were absent. For each input, a feasible comparison sequence was constructed with `R=N`: sort the array after the first `N` Jerry swaps, then conjugate those sorting swaps through the later Jerry moves to schedule them in the rounds. The resulting output was checked against the simulator. Its efficiency is stored as `H`; `B=2H` is a positive baseline proxy. The intended answer-file values may differ.

## 229 — ten range additions

Exactly ten nonempty intervals with integral additions in `[-x,x]` are required. Difference-array accumulation followed by an `O(n log n)` LIS calculation finds the actual length. The reported first-line length must equal it. Duplicate temperatures use strict increase (`bisect_left`).

## 247 — transformation operations

Values may become any integers during an operation; only the input values have the stated bounds. Sum is invariant. For `N>=3`, equal sum is also sufficient: four pair operations can transfer one unit between two positions while restoring a third. For `N=2`, only the original vector and its single involution are reachable. A correct `No` earns 100. A `Yes` sequence is simulated exactly.

**Imperfect reference:** the original `m_std` was absent. For each feasible official case, the supplied reference file contains a constructive sequence of four-operation unit transfers, validated by the checker before it uses the sequence length as `m_std`. This is a feasible but potentially longer substitute for the intended standard solution. Zero-operation and zero-baseline rules follow the statement.

## Verification

Each checker was run on a constructed valid output and a constructed invalid output. The 111, 183, 207, and 247 reference constructions scored 60 on representative cases. The four bracket patterns and the statement's 205 sample were accepted, as were 100 randomized chains of bracket operations and a near-maximum-operation stress case. Large 42 and 48 grid packings and all three 207 comparison outputs were checked. The checker implementations and tests used only the provided statements and inputs.
