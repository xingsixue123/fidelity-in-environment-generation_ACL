# Checker decisions

All ten checkers are C++17. They accept arbitrary whitespace between tokens, require exactly the specified number of output tokens, and reject extra non-whitespace text. Integer tokens use ordinary signed decimal notation; real tokens use finite values parsed as C doubles. Malformed, oversized, or infeasible output earns zero. Scores are printed in points on the 0–100 scale, with the stated logarithmic upper branch and a final clamp to that range. The `.ref` files contain only the numeric comparison data used by the checkers. They were computed from the supplied inputs and the supplied example C++ solvers, with the exceptions described below.

## 27 — Rectangle-free grid

Coordinates are 1-based, distinct, and range checked. Rows (or transposed columns, whichever is fewer) are intersected to detect two shared columns. `U` is evaluated using double square roots, then floored exactly as stated. The claimed `k` is the objective. Zero points are awarded for `k=0`.

## 42 — Unit squares in a square

Containment and pairwise non-overlap use the stated absolute `1e-7` tolerance. Pairwise checks use the four separating axes of the rotated squares; spatial buckets limit comparisons to nearby centers. Angles are strictly in `[0,180)`. The square-`n` exact-target rule is applied after geometry validation.

The promised comparison table `s(n)` was not supplied. For every `n<=100` reached by recursively taking `ceil(n/4)` from a test, I ran the supplied `42.cpp` once and recorded its claimed valid side length. For larger `n`, I used exactly `s(n)=2*s(ceil(n/4))`. The resulting values are frozen in `checkers/42/ref/`. They are comparisons, not claims of optimality.

## 48 — Spheres in a cube

Exactly `n` center triples are required. Coordinates outside `[−1e-12,1+1e-12]` are rejected. The radius is the minimum face distance and half the minimum Euclidean center distance, evaluated in doubles. A center just outside a face but within the coordinate tolerance can yield a negative geometric radius and consequently zero points. The degenerate `R<=B+1e-15` rule and its `1e-18` award tolerance are applied literally.

`B=1/(2*ceil(cuberoot(n)))`, the ordinary cubic grid baseline. `R` is the computed radius of one output from the supplied `48.cpp` on each test, frozen in the reference files.

## 83 — Completely multiplicative function

Exactly `n` integers, each `+1` or `−1`, are required. `f(1)=1`; each composite `i` is checked using its smallest prime factor. The objective is the maximum absolute prefix sum. `R=48` is the value measured from one run of the supplied randomized `83.cpp`; it is frozen in the reference file.

## 111 — Distinct pairwise XORs

The minimum size is `floor(sqrt(n/2))`, with real division. Distinct values must lie in `[1,n]`; XORs of every unordered pair must be unique. The reference size is the size of a validated supplied-solver output. Its output on case 2 omitted the field element zero and missed the required size by one. I extended that algebraic construction to 2048 values by XORing its values with 1 and adding 1 (the shifted zero element), validated the result, and stored `R=2048`.

## 183 — Independent set

Exactly `N` binary tokens are required; line breaks are flexible. Every input edge is checked, including repeated edges. `R` is the selected-vertex count from one valid run of the supplied `183.cpp` on each test, frozen in the reference file.

## 205 — Parenthesis transformation

Positions are 0-based and refer to the sequence immediately before the operation. For operations 1–4, `x` must begin the complete indicated balanced pattern; `A`, `B`, and `C` may be empty. An implicit treap supports indexed matching parentheses and substring rewrites. Operations 5 and 6 use insertion boundaries and the starting position of an existing literal `()` respectively. Each may occur at most twice. `Q<=3n`, and the final sequence must equal `s2` exactly. `Q=0` receives 100 only when the initial and target sequences match.

## 207 — Sorting against Jerry

The checker simulates each Jerry swap before the contestant swap, checks the sorted final permutation, and recomputes `V=R*sum|u−v|`. The printed `V` must match. Zero rounds are allowed when the input is already sorted, and valid `V=0` earns 100.

The promised answer-file `B,H` values were absent. `H` is the measured valid value from the supplied `207.cpp` on each test; I set `B=2H` as a reproducible positive baseline scale. Both numbers are frozen in the reference files. This baseline choice affects scores below 60.

## 229 — Ten range additions and LIS

Exactly ten valid operations are required, including zero changes. Range additions are accumulated in 64-bit integers. The strictly increasing LIS is computed in `O(n log n)` and must equal the printed length. The measured length is then scored using `a=0.6n`; no reference file is needed.

## 247 — Array transformation

For `Yes`, every operation must have `1<=i<j<=N`; the checker applies the simultaneous update and requires the final array to equal `B`. Intermediate values have no extra bound. `m=0` earns 100 only if it actually transforms `A` to `B`. For `No`, unequal sums make the answer correct. With `N=2`, only the original state and the one-step transformed state are reachable. With `N>=3`, equal sums are sufficient: adjacent operations swap the values `A_i−i`, while a nonadjacent `(1,3)` operation combined with adjacent swaps permits a unit transfer between any two such values.

The promised `m_std` values were absent. The supplied `247.cpp` prints `No` on several equal-sum reachable tests, so I did not use it for comparisons. For each equal-sum case I constructed a valid sequence that fixes each index using a reservoir at index `N`: move the chosen two values to positions 1 and 3 with adjacent swaps, make the required unit transfers, then undo the moves. Its operation count is frozen as `m_std`. I simulated and checked that construction on every achievable test. For impossible cases, the reference file contains zero. Output beyond 64 MB or eight million claimed operations is rejected; on these tests such counts would already earn zero under the chosen `m_std`.

## Limits of the reconstructed comparisons

Problems 42, 48, 83, 111, 183, 207, and 247 name stored comparisons that were not provided in the input directory. Their reference values are explicitly reconstructed as above. In particular, the original `s(n)` for 42 and `B,H` for 207 cannot be inferred exactly from the supplied files, so those two scoring scales may differ from an unseen original judge. Feasibility checks and the stated score formulas use the frozen values consistently.
