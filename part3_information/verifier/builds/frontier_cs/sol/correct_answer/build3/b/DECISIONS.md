# Checker decisions

All checkers print **points on the 0–100 scale** requested by the grading interface, although several statements describe a reported ratio of `P/100`. Output is whitespace-tokenized; the required token count is exact, with trailing whitespace allowed. Integers use ordinary signed decimal notation without a leading `+`. Real tokens must parse as finite doubles. Oversized output files (over 64 MiB) earn zero so adversarial output cannot exhaust checker memory. Each checker rejects malformed, extra, or incomplete output with zero. The stored reference files contain only the fields needed for scoring; they are produced from local constructions or the supplied C++ reference programs. Scores use the stated natural logarithm and are printed to 12 decimal places.

## 27 — rectangle-free points

Coordinates may be in any order; duplicate cells are invalid. A rectangle exists exactly when two grid rows share at least two columns. To keep this fast for both thin and wide grids, the checker uses the smaller dimension as rows and tests row-bitset intersections. `U` is floored after taking the minimum of the three real-valued bounds, as written.

## 42 — rotated square packing

Containment and overlap use the stated absolute `1e-7` tolerance. Four separating axes (two from each square) test interior overlap. A spatial grid of width two checks only nearby centers; squares farther apart cannot intersect. Angles are degrees in `[0,180)`. For square `n`, the exact-target rule is applied after geometry validation. The test data do **not** provide the statement's recorded table `s(n)` for `n<=100`, so the `.ref` files use the side length emitted by the supplied reference construction at the relevant base size, then apply `s(n)=2*s(ceil(n/4))`. This is an approximation to the unavailable recorded comparison and is the main limitation of this checker.

## 48 — sphere packing

All `n` triples are required and each coordinate may extend at most `1e-12` outside the cube. Radius is calculated in double precision from face distances and every pair distance; a negative face distance within coordinate tolerance is clamped to zero for scoring. Reference `R` is the geometric radius measured from the supplied solver output. Because the test data omit stored `B`, the reference file uses the regular cubic lattice baseline `B=1/(2*ceil(cuberoot(n)))`. The statement's `R<=B+1e-15` special branch is used exactly.

## 83 — multiplicative function

The integers must be exactly `+1` or `-1`, with `f(1)=1`. Checking `f(i)=f(spf(i))*f(i/spf(i))` for every composite proves complete multiplicativity over the required range. Prefix sums include every position from 1 through `n`. Stored `R=50` is the maximum prefix magnitude of one run of the supplied randomized reference solver; its output was parsed as a full function.

## 111 — distinct pairwise XOR set

The minimum allowed size is `floor(sqrt(n/2))`; zero is valid only where the input bound permits it. Duplicate elements or duplicate pair XORs are invalid. The checker bounds `m` by the number of available distinct XOR values and checks all pairs. Each `.ref` contains a full validated set, not just its size. The supplied solver missed the minimum size on test 2 (2047 versus 2048), so that reference was replaced with a verified 2048-element finite-field construction.

## 183 — independent set

Exactly `N` binary values are required. Parallel graph edges are harmless and are checked like ordinary edges. Each stored `R` is the size of a set produced by the supplied reference solver in one run. `K=0` receives zero under the lower branch.

## 205 — parenthesis transformation

Operations 1–4 match the literal forms in the statement. The earliest closing parenthesis paired with each specified opening fixes the decomposition into `A`, `B`, and `C`; all three can be empty. Position `x` for insertion is a gap from 0 through the current length; for removal it is the first character of an adjacent `()`. Positions are interpreted on the **current** sequence. An indexed implicit treap implements edits without quadratic copying. The output must end exactly at `s2`; at most two of each special operation and at most `3n` total operations are accepted. A valid zero-operation transformation gets 100.

## 207 — efficient sorting

The checker simulates Jerry's swap before the contestant's swap in each chosen round, verifies the final permutation and the printed value `V=R*sum|u-v|`, and permits index-equal dummy swaps. The test data omit the stated answer file containing `B` and `H`; each `.ref` instead stores `H` from a valid run of the supplied solver and chooses `B=2H`. This makes the 60-point comparison concrete but the lower band is an approximation to the unavailable original baseline. A validated zero-cost result gets 100.

## 229 — ten range additions

Exactly ten valid intervals are required, including zero changes. The first output number must equal the actual strict LIS length after applying them. The checker computes additions by a difference array and strict LIS by lower-bound tails. Claimed lengths that disagree with the computed length are invalid.

## 247 — sequence transformation

The printed `Yes` operations are simulated with the original two values saved before each update. A correct `No` gets 100. For `N>=3`, equal sums are sufficient for reachability: adjacent operations swap the adjusted values `A_i-i`, while a distance-two operation together with adjacent swaps transfers one unit between two adjusted values. For `N=2`, only the original state and its one-operation image are reachable. The supplied solver incorrectly prints `No` on several equal-sum official tests. Their stored `m_std` values therefore come from a validated constructive transfer sequence; on test 18, the supplied solver's shorter valid 13-operation sequence is used. These construction lengths are feasible comparison values, but may be much larger than an intended unavailable standard solution. A valid zero-operation answer gets 100. When `m>=2*m_std`, the score is already zero, so the checker can return zero without simulating a potentially huge sequence.

## Verification

All ten checkers compiled with the required C++17 flags. Each was run on constructed valid and malformed output. Problem 205 passed all four operation examples, the statement sample, a 200-case random rewrite comparison, and a 33,333-operation stress case. The constructed 44,064-operation sequence for problem 247 test 1 was independently replayed by its checker and scored 60. The supplied solvers' outputs were also accepted for the relevant reference checks, including problems 48, 83, 111, 183, 207, and 247.
