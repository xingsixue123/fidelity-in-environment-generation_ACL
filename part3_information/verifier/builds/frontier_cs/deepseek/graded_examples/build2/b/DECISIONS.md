# Checker decisions

All checkers print `POINTS <x>` as their last line, return `POINTS 0` for malformed or infeasible output, and never trust the contestant's own score/claims further than the statement allows.  Output parsing is strict: the expected number of tokens is required and non-whitespace trailing tokens make the output invalid.  Floating point output is printed with 12 significant/fractional digits.

## 111 -- Distinct Pairwise XOR Set (`check.cpp`)
- Parsing: first token is `m`, then exactly `m` integers, all distinct and in `[1,n]`.
- Validity also requires the statement's minimum size `m >= floor(sqrt(n/2))`.
- Pairwise XOR uniqueness: the total number of pairs is bounded by the number of possible XOR values (`< 2^ceil(log2(n+1))`); outputs above that bound are rejected immediately.  Otherwise all XORs are sorted and checked for duplicates.
- Reference `R` is supplied per case in `ref/<case>.ref` (obtained from the owner's graded reference size; for example case 2 has `R=2048`, case 5 `R=2404`).  The score is `60*X/R` below 60 points and `min(100,60+ln(X/R))` above.

## 183 -- Maximum Independent Set (`check.cpp`)
- Parsing: exactly `N` tokens, each `0` or `1`.
- Validity: no edge may have both endpoints selected (duplicate edges are harmless).
- `R` is supplied per case in `ref/<case>.ref`, derived from the graded reference solution sizes (`4200,4200,4154,4154,3000,1830,1599,3475,3512,3512`).
- Score: `P_low = 60*K/R`; the upper branch is `60+ln(K/R)`.

## 205 -- Sequence Transformation (`check.cpp`)
- Parsing: `Q` with `0 <= Q <= 3n`, then exactly `2Q` integers.  Operations 5/6 are limited to two uses each.
- Operations 1-4 are applied to the current string using 0-based positions.  The checker locates the matching parentheses of the relevant outer opens and verifies that the A/B/C decomposition exists; the RHS is produced by reordering the original character chunks.  Positions are interpreted as the starting index of the leftmost `(` of the pattern.
- Op 5 inserts before position `x` (`x == len` allowed).  Op 6 requires `s[x:x+2] == "()"`.
- The string is held in an implicit randomized treap, so even `Q = 3n` operations with long substrings are handled without quadratic copying.  Final string must equal `s2` exactly.
- Scoring uses `P_low = 60*max(0,(3n-Q)/(1.1n))`; `Q=0` (which necessarily means `s1==s2` after validation) gets 100; otherwise the upper branch is `60+ln(1.9n/Q)`.  No reference file is needed.

## 207 -- Efficient Sorting (`check.cpp`)
- Parsing: `R`, exactly `R` pairs `(u,v)` with `0 <= u,v < N`, then the claimed `V`; exactly `2+2R` tokens.  `0 <= R <= M`.
- Simulation: before each contestant swap, Jerry's planned swap for that round is applied.  The array must be exactly `0..N-1` after all rounds, and the printed `V` must equal `R * sum |u-v|`.
- Reference file contains `B H` (baseline and target efficiency values).  Case 1 uses `B` derived from the owner's single positive graded point and `H=0`.  Cases 2 and 3 use `B` equal to the graded valid solution's `V`, which reproduces the owner's zero for valid-but-not-better outputs.  **This is the least faithful reference reconstruction**: the real answer file's `B,H` for cases 2/3 were not recoverable from the evidence, so hidden submissions that beat the supplied `B` may be scored differently.
- Score: `V=0` gets 100; otherwise `60*max(0,(B-V)/(B-H))`, with the logarithmic upper branch using `H/V`.

## 229 -- LIS after Ten Range Additions (`check.py`)
- Parsing: exactly 11 lines / 31 tokens: claimed length and ten `(l,r,d)` triples.
- Validity: `1 <= l <= r <= n`, `-x <= d <= x`.  The ten additions are applied and the strict LIS is computed in `O(n log n)`.
- The claimed first number must equal the recomputed LIS length.
- Score: `P_low = 100*len/n`; below 60 points this is used directly, above it `60+ln(len/(0.6n))`.  No reference file needed.

## 247 -- Sequence Transformation (integer version) (`check.py`)
- Parsing is strict: `No` must be the only token; otherwise the first token must be `Yes`, followed by `m` and exactly `2m` indices with `1 <= i < j <= N`.
- Operations use simultaneous old values: `(A_i,A_j) -> (A_j-1, A_i+1)`.  The output must transform `A` into `B` exactly.
- Reachability: for `N >= 3` it is exactly `sum(A)==sum(B)`; `N == 2` is handled by checking the two-state orbit; `N == 1` requires equality.
- A correct `No` gets 100.  A valid `m=0` solution gets 100.
- Reference `m_std` is supplied per case in `ref/<case>.ref`.  The values used are the operation counts of the consistently-produced reference solver seen in the graded files (`649,913,...,2944`); unsolvable cases use `0`.  **Caveat:** for small cases this reference solver is not always optimal (for example, the graded reference for case 18 uses 18 operations while 7 exist), but the grading evidence is consistent with these stored reference counts, and all three graded submissions match.

## 27 -- Rectangle-Free Grid (`check.cpp`)
- Parsing: first `k`, then exactly `k` distinct in-range cells.
- Rectangle detection is adaptive: group by the smaller of the two dimensions and test pairwise intersections of sorted groups; because `n*m <= 100000`, the smaller dimension is at most ~316, giving at most ~3e7 basic operations.
- Score follows the statement exactly with `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, `a=0.9U`, and `L(x)=100*min(1,x/(1.5U))`.

## 42 -- Packing Unit Squares in a Square (`check.cpp`)
- Parsing: exactly one real `L` plus `3n` reals.  All must be finite; angles must satisfy `0 <= a < 180`.
- Containment: each of the four corners must be within `[0,L]` with maximum outward violation at most `1e-7`.
- Non-overlap: separating-axis test on the two squares' edge directions, using the minimum projection overlap (penetration depth).  Interior overlap is allowed only up to `1e-7`.  A uniform spatial hash (unit cells) avoids quadratic pair checking for large `n`.
- If `L > 1e9`, the score is below meaningful precision and the checker reports 0 rather than attempting huge grid indices.
- For perfect-square `n`, the exact-target rule `100` iff `L <= sqrt(n)+1e-12` is used.  Otherwise the comparison side `s(n)` is read from `ref/<case>.ref`; values for the official cases were reconstructed from the graded points and the recursion `s(n)=2*s(ceil(n/4))`.  Sample `n=11` is not an official test.

## 48 -- Sphere Packing in a Cube (`check.cpp`)
- Parsing: exactly `n` finite triples.  Coordinates must be in `[0,1]` up to `1e-12`; otherwise the output is rejected.
- `rho = min(0.5*min_{i<j} ||c_i-c_j||, min_i dist(c_i, boundary))`, computed in double precision with the exact formula from the statement.
- Score uses the statement's `R <= B+1e-15` special rule, then the lower band `60*(rho-B)/(R-B)` or the logarithmic upper branch `60+ln(rho/R)`.
- `B` is the natural grid baseline `1/(2*ceil(cuberoot(n)))`.  `R` is stored in `ref/<case>.ref`: for cases 1 and 9-15 it was reconstructed exactly from the graded points; for cases 2-8 the graded baseline outputs all score 0 and do not reveal `R`, so `R=1.2*B` is used.  **This is imperfect for hidden submissions on cases 2-8**; all graded submissions still match.  Case 15's ex3 file is absent (TLE) and the harness does not invoke the checker there.

## 83 -- Completely Multiplicative Function (`check.py`)
- Parsing: exactly `n` integer tokens, each must be `+1` or `-1`; `f(1)` must be `1`.
- Complete multiplicativity is verified with a smallest-prime-factor table: `f(i) == f(spf(i))*f(i/spf(i))` for every `i >= 2`.
- `M = max_i |prefix_i|`; the reference `R=7` is stored in `ref/1.ref` (derived from the graded valid submission: `M=13` and score `60*R/13`).
- Score: `60*R/M` below 60 points, otherwise `60+ln(R/M)`.

## Testing performed
- Every checker was run on all three graded submissions for every test case; all computed points agree with the owner's `grade.json` within `2e-5` (and with better precision in practice).
- 205 was additionally tested on 100+ randomly generated valid transformation sequences, including operations 5/6, and on the statement sample.
- 42 was tested on the statement sample and on all graded valid packed outputs (including `n=75592`).
- 27 was tested on the sample and on rectangle/non-rectangle constructed cases.
- 111, 183, 229, 247, 48 and 83 were tested on valid/invalid constructed outputs in addition to the graded files.
