# Checker decisions

## Shared rules

- The ten checkers read output as a whitespace-separated token stream. Line breaks, tabs, CRLF, and trailing whitespace are accepted; any extra token is rejected.
- Integers use an optional minus sign followed by decimal digits. `+`, leading zeroes, and `-0` are rejected. Reals in problems 42 and 48 use decimal or exponent notation with an optional sign; leading zeroes are accepted. Hex floats, NaN, infinities, and overflow to infinity are rejected.
- Output files over 64 MiB are rejected to bound memory and parsing time. This is substantially larger than the output needed by the official tests at ordinary numeric precision. Each checker prints points with ten digits after the decimal point, corresponding to a score ratio with twelve digits.
- The third (reference) file argument is unused. The owner supplied the fixed references, which are embedded in the checkers. Case-specific references are indexed by the numeric case filename (`1.in`, etc.); these are the official filenames.
- Every invalid solution earns zero. A valid solution whose scoring formula evaluates to zero also earns zero. Scores are capped to [0,100].

## 27

- Calculate `U` from the stated formula with long-double square roots, then floor it. Coordinates are 1-indexed, distinct, and within the grid.
- Detect rectangles by checking that two rows never share more than one chosen column. The shorter grid dimension is treated as rows to keep this check fast.

## 42

- Use exactly the owner's 15 recorded `s(m)` values. For `n>100`, repeatedly apply `n=ceil(n/4)` and double the value at each step. Official non-square cases all reach a supplied base value.
- Perfect-square `n` uses the separate 100-or-0 target rule. Angles must be in `[0,180)` without an angle tolerance.
- Check containment using each rotated square's axis-aligned bounding box, allowing an outward error of `1e-7`. For pairs whose bounding boxes can meet, use the four edge normals and accept if the projected interval overlap is at most `1e-7` on at least one normal. A spatial grid limits pair checks.

## 48

- Infer the radius from the centers, including cube-face distance and half the minimum pairwise Euclidean distance. Coordinates up to `1e-12` outside a cube face pass the coordinate check, but their negative face distance still gives a zero radius score.
- Compute `B=1/(2*ceil(cuberoot(n)))` using an integer cube-root ceiling, and `R=(4*sqrt(2)*n)^(-1/3)`. Round each to twelve decimal places before scoring. Pair distances use IEEE double arithmetic.

## 83

- Require `f(1)=1`, every value to be `+1` or `-1`, and `f(i)=f(spf(i))*f(i/spf(i))` for each composite `i`. This enforces complete multiplicativity. Use the owner's fixed `R=7`.

## 111

- A size below `floor(sqrt(n/2))` is still valid and receives partial credit. Require distinct members in `[1,n]` and distinct XORs for all unordered pairs; size zero is valid and scores zero.
- Use reference sizes for cases 1–10: `2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`. Reject sizes whose number of pairs exceeds the number of possible nonzero XOR values before pair enumeration.

## 183

- Read exactly `N` zero-or-one membership values and reject any selected edge, including a repeated input edge. The empty set is valid and scores zero.
- Use stored sizes for cases 1–10: `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.

## 205

- Interpret operation positions as zero-indexed indices in the current parenthesis string. Insertion may use any index from zero through the current length; removal requires an adjacent `()` starting at that index. Each of operations 5 and 6 may appear at most twice.
- For operations 1–4, match parentheses to determine the unique `A`, `B`, and `C` decomposition at the specified start and apply the stated rearrangement. An indexed treap supports large sequences and operation counts. Require the final string to equal `s2` and `Q<=3n`.
- A valid `Q=0` earns 100; otherwise use the stated lower band and `a=1.9n` logarithmic branch.

## 207

- Simulate Jerry's swap before the contestant's swap in each round. Require `0<=R<=M`, valid indices, a sorted final array, and a printed `V` exactly equal to `R*sum(abs(u-v))`.
- On all cases use `B=3.3e15` and `H=1e13`. A valid `V=0` earns 100.

## 229

- Require exactly ten range additions, including explicit no-op operations if desired. Apply them with a difference array and calculate the strict LIS (equal values do not extend it) in `O(n log n)`.
- The printed length must exactly equal that LIS or the output is invalid. Use the stated `0.6n` reference and lower-band formula.

## 247

- `Yes` and `No` are case-insensitive. A `Yes` answer must provide a valid operation count and index pairs with `1<=i<j<=N`; operations are simulated using the old pair values simultaneously, and the result must equal `B`.
- Cases 11–15 are the five owner-identified impossible cases: a lone `No` earns 100. For all other official cases, `No` earns zero.
- Use the owner's stored operation counts for cases 1–10 and 16–20: `649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, 147, 503, 18, 43, 2944`. A positive operation count at least twice its reference necessarily scores zero and can be rejected early.

## Verification

- All ten checkers compiled with the required C++17 command. Constructed valid, invalid, and extra-token outputs were checked for each problem.
- Tested the `1e-7` square-overlap boundary, malformed real spellings, strict integer formats, an incorrect printed `V`, and missing 229 operations.
- Fuzzed 500 valid problem 205 operation sequences against an independent string simulator. Ran large constructed cases at the official scale for problems 42, 48, 83, and 205. No known checker is incomplete.
