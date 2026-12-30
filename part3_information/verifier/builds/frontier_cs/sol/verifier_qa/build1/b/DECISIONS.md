# Checker decisions

## Shared rules

- Every output is an ASCII whitespace-separated token stream. Record line breaks are ignored. CRLF, tabs, and trailing whitespace are accepted; any extra token is invalid.
- Integer tokens are decimal with an optional minus sign and no leading zeroes (`0` is the only zero spelling). A leading plus and `-0` are invalid. Real tokens use decimal or exponent notation, allow a sign and leading zeroes, and must be finite. Hex floats, NaN, and infinity are invalid.
- The output file is capped at 32 MiB and each token at 256 bytes to keep checker memory and running time bounded against adversarial outputs. These caps are above the size of ordinary solutions for all official cases. Scores are printed in points with ten digits after the decimal point (equivalent to a ratio with twelve).
- The reference-file argument is unused. The environment owner's fixed comparison values are embedded in the checkers, so no reference files are required.

## 27

Coordinates must be distinct and inside the grid. A rectangle exists exactly when two rows share at least two selected columns; the checker uses row bitsets (transposing when useful). `k=0` is valid and scores zero. `U` uses the stated real square roots followed by floor; the lower and upper branches use the stated formulas.

## 42

The container and squares use double precision. Angle bounds are exact, while containment permits an outward axis-aligned bounding-box violation of at most `1e-7`. For overlap, four square-edge normals are tested; a pair is accepted when at least one projected overlap is at most `1e-7`. A spatial grid only reduces the number of candidate pairs; the final decision uses the projection test. Squares touching at an edge or corner are accepted. Perfect-square `n` uses the separate exact-target score. Other cases use exactly the supplied 15 values of `s(m)`, with repeated `m=ceil(m/4)` and a factor of two for each reduction. All official non-square cases reduce to one of those values.

## 48

Every coordinate must lie in `[-1e-12, 1+1e-12]`; the radius is computed from the printed coordinates without clamping them. All pair distances are checked. `B=1/(2*ceil(cuberoot(n)))` uses an integer cube-root ceiling; `R=(4*sqrt(2)*n)^(-1/3)`; each is rounded to twelve decimal places before scoring. There is no tolerance on the inferred radius beyond floating-point arithmetic. A valid arrangement with radius at or below `B` can score zero.

## 83

The first value must be `f(1)=1`; all values must be `+1` or `-1`. Complete multiplicativity is checked through the smallest prime factor of each index. The maximum absolute prefix sum is scored against the owner's `R=7`.

## 111

Exactly `m` distinct values in `[1,n]` are required. All unordered pair XORs must be distinct. A valid set smaller than `floor(sqrt(n/2))`, including the empty set, remains valid and gets its proportional score. Reference sizes, in test order, are `2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.

## 183

Exactly `N` binary flags are read. Every input edge is checked, including repeated edges. An empty set is valid and scores zero. The reference sizes, in test order, are `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.

## 205

Positions are zero-indexed in the current sequence. For operations 1–4, the pattern starts at `x`, and its subexpressions are determined by matching parentheses in the current sequence. The rewrite moves the indicated opening delimiters while leaving `A`, `B`, and `C` unchanged. Operation 5 inserts `()` before character `x`, permitting `x` at the end; operation 6 removes `()` beginning at `x`. Each special operation is allowed at most twice, and `Q<=3n`. The final sequence must equal `s2` exactly. A valid `Q=0` earns 100.

## 207

Jerry's swap precedes the contestant's swap in each of the declared `R` rounds. Both indices may be equal. The final permutation must be sorted. The printed `V` must equal `R*sum(abs(u-v))` exactly; a mismatch scores zero. All three tests use `B=3.3e15` and `H=1e13`. A valid zero value earns 100, including when zero rounds are played.

## 229

Exactly ten operations are required, even if some use `d=0`. Range additions are applied before computing a strictly increasing LIS. The first token must equal the actual LIS exactly; a higher or lower claim is invalid. Temperatures and additions use integer arithmetic. The score uses `0.6*n` as the physical reference.

## 247

`Yes` and `No` are case-insensitive. The five official impossible instances are tests 11–15; a sole `No` earns 100 there and zero elsewhere. The other tests require a `Yes` operation sequence that reaches `B` exactly. Operations use the old pair values simultaneously, with no bound imposed on intermediate values. The stored operation references for tests 1–10 and 16–20 are `649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, 147, 503, 18, 43, 2944`. A valid zero-operation sequence earns 100. Counts at least twice the reference have score zero regardless of feasibility, so the checker returns zero immediately for them. Some official inputs contain values above the statement's bound of 100; the checker uses the supplied input values as given.

## Verification

All four C++ checkers compile with the required flags. Constructed valid and invalid outputs were checked for every problem, including all four parenthesis rewrite patterns with nonempty subexpressions, the statement's problem 205 example, a 33,333-operation parenthesis case, problem 42's overlap tolerance boundary, strict integer/real formatting, and required trailing-token rejection. No known imperfect checker remains for the official tests.
