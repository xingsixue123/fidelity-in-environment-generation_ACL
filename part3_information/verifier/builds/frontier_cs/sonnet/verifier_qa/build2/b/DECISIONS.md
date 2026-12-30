# Checker decisions

All ten problems have a checker `checkers/<id>/check.cpp` (C++17, `g++ -O2 -std=gnu++17 -I checkers/<id>`).
Each directory also holds a copy of `common.h` (shared token reader / number parsers / `POINTS` printer).
None of the checkers is known to be imperfect with respect to the statement plus the owner's answers; the
only soft spots are listed per problem under "Limits of the verification".

## Conventions shared by every checker

* **Tokenisation (owner answers 11, 12).** The contestant file is read as a stream of whitespace-separated
  tokens (space, TAB, LF, CR, VT, FF). Line layout is not enforced, CRLF is fine, blank lines are fine.
  After the last token the answer requires, only whitespace may follow; any other content scores 0.
  Too few tokens also score 0.
* **Integers** are `-?[0-9]+` with no `+`, no leading zeros (except the single token `0`), no `-0`. Anything
  that does not fit a signed 64-bit integer is a format error. `1.0`, `1e3`, `0x10` are not integers.
* **Reals (problems 42, 48 only; owner answer 17).** Optional sign, digits with at most one `.`
  (`.5` and `5.` are accepted, at least one digit is required), optional `e/E` exponent with optional sign
  and at least one digit. Hex floats, `inf`, `nan`, `infinity` etc. are format errors; values that overflow
  to infinity are rejected. Sign and leading zeros are fine for reals.
* **Output of the checker.** Optional diagnostic lines, then the last line `POINTS <x>` with 10 decimals
  (`%.10f`, i.e. points/100 to twelve decimals, owner answer 16). Never rounded to integers. x is clamped
  to [0,100]. Exit status is always 0; exceptions / bad_alloc are caught and print `POINTS 0`.
* **Invalid / infeasible output scores 0.** A diagnostic line `INVALID: <reason>` is printed first.
* **Size of the contestant output (owner answer 18, my judgement).** No fixed size cap. The file is
  streamed and the checker stops as soon as it has read what the answer requires (plus one look for trailing
  garbage), so memory does not depend on the output size. A single token longer than 4095 characters is
  rejected as malformed (no legitimate number is that long). Time is bounded by the file size only for
  whitespace-only tails.
* **Reference files (owner answer 19, my judgement).** Only 111, 183 and 247 need per-test numbers that the
  input does not determine; those are in `checkers/<id>/ref/<case>.ref` (one integer per file) *and*
  embedded in the checker keyed by the input (n for 111, (N,M) for 183, a token hash for 247), used if the
  ref file is missing, empty or unparsable. The ref files contain only the owner's thresholds (no solutions),
  so nothing needs to be secret from contestants. All other problems derive their constants from the input
  and the owner's formulas inside the checker and need no ref file (none is provided, the empty file passed
  by the environment is ignored).
* **Test order.** "In test order" in the owner's lists = numeric order of the case names `1, 2, 3, ...`
  (not lexicographic). Sanity evidence: 183 has equal R for the two inputs with equal N (tests 3/4, 9/10);
  111's larger R (2404, 2294) are exactly tests 5 and 10 with the largest n; 247's five "impossible"
  instances are exactly tests 11-15, the only ones whose `sum(A) != sum(B)` (the sum is invariant under
  the operation, so they are provably impossible).
* **Scoring shape.** Every problem uses the statement's rule "lower band up to the 60-point reference, then
  `min(100, 60+ln(ratio))`". Floating point: `double`; the 60-point boundary is continuous so tiny rounding
  there changes nothing.

## 27 - rectangle-free grid set
* Validity: `0 <= k <= n*m`, exactly k pairs, each in range, all distinct, no 4 corners of an axis-parallel
  rectangle. Rectangle test: points are grouped by the longer dimension; every pair of "short-dimension"
  indices may appear in at most one group (bit matrix of size min(n,m)^2 <= 316^2; at most about 50k pair
  visits before a repeat is certain, so adversarial inputs are cheap).
* Score: `K=k`, `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` computed exactly with integer square roots
  (`floor(n*sqrt m) = isqrt(n^2 m)`). `L = 100*min(1,max(0,K/(1.5U)))`; `P = L` if `L<=60` else
  `min(100, 60+ln(K/(0.9U)))`. `k = 0` is valid and scores 0 (no zero-objective exception for maximisation).

## 42 - unit squares in a square
* Validity per statement + owner answer 13. Containment: AABB of each square (half extent
  `0.5(|cos|+|sin|)`) may stick out of `[0,L]^2` by at most 1e-7. Non-overlap: separating-axis test with the
  four edge normals; a pair is accepted iff on at least one axis the projected intervals overlap by at most
  1e-7 (overlap = `h_a + h_b - |centre distance along axis|`; negative = gap). `0 <= a < 180` strictly; 180 or
  negative angles are invalid. L must be finite and positive; **I additionally reject `L > 1e15`** (double
  precision cannot resolve a 1e-7 tolerance there; such an L would earn < 1e-10 points anyway).
* Broad phase: hash grid of cell 1.5 (> sqrt 2) with incremental insertion and early exit, so piles of
  coincident squares stop at the first conflicting pair; n = 75 592 valid grid checks in ~0.07 s.
* Score uses the **claimed L** (the first line) as x, as the statement defines it. Non-square n:
  `s(n)` = owner's recorded values for m in {5,10,17,19,26,28,29,44,55,66,67,68,74,85,89}, used verbatim; for
  other n `s(n) = 2*s(ceil(n/4))` repeatedly until n is a stored value (n<=100). All 20 official n resolve
  this way (verified); if some other n<=100 not in the table appeared, the code prints a NOTE and falls back to
  `ceil(sqrt n)`, which cannot happen on the official tests. `P = 60 s/L` if that is `<= 60` else
  `min(100, 60+ln(s/L))`.
  Perfect-square n: 100 if `L <= sqrt(n)+1e-12`, else 0 (valid output required). None of the 20 official n is a
  perfect square.

## 48 - sphere packing in the unit cube
* Exactly `3n` real tokens (n from the input). Each coordinate must lie in `[-1e-12, 1+1e-12]`.
* Radius `rho = min(0.5 * min pairwise distance, min distance of a centre to a cube face)`, in double
  precision exactly as in the statement (sweep over centres sorted by x with pruning, so O(n^2) worst case; n <= 4096
  officially). A coordinate in `[-1e-12,0)` gives a negative face distance and therefore 0 points.
* `B` = `1/(2*ceil(n^(1/3)))` with an exact integer cube-root ceiling, `R = (4*sqrt(2)*n)^(-1/3)`, both rounded
  to 12 decimals via `%.12f` and used as the rounded numbers (owner answers 2, 3; the examples
  0.166666666667, 0.445449359070, 0.280615512077, 0.035076939010 are reproduced). `P = 60*max(0,(rho-B)/(R-B))`
  if that is `<= 60`, else `min(100, 60+ln(rho/R))`. The `R <= B + 1e-15` special rule is implemented
  (`60` iff `rho + 1e-18 >= R`) but never fires. Perfect-cube grids give exactly B and therefore 0.

## 83 - multiplicative function with small prefix sums
* n comes from the input (10^6). Exactly n integer tokens, each exactly `1` or `-1`. `f(1) = 1` is required
  (forced by multiplicativity with |f|=1) and `f(i) = f(spf(i)) * f(i/spf(i))` for every `i >= 2` is checked
  with a linear sieve, which is equivalent to complete multiplicativity on `[1,n]`.
* `M = max |prefix sum|`; `R = 7` (owner answer 4, I re-derived that the stored function has max prefix sum 7
  and the f(3)=+1 variant has 13). `P = 60R/M` if `<= 60` else `min(100, 60+ln(R/M))`; `M = 0` cannot occur.

## 111 - distinct pairwise XOR set
* Output: `m`, then exactly m distinct integers in `[1,n]` with pairwise-distinct XORs. `m = 0` is a valid
  empty set (0 points). The statement's lower bound `floor(sqrt(n/2))` is **not** enforced (owner answer 7):
  any valid set scores `60*X/R`, with `min(100, 60+ln(X/R))` above R.
* Pigeonhole shortcut: if `m(m-1)/2 > 2^bits - 1` (bits = bit length of n) the set cannot be valid, so it is
  rejected without reading further. Pair check uses a bitset of all XOR values; at most 2^bits pair visits.
* R: owner's stored values by test (2048,2048,2048,2048,2404,2048,2048,2048,2048,2294); missing everything ->
  falls back to `floor(sqrt(n/2))` with a NOTE (cannot happen on official tests).

## 183 - maximum independent set
* Exactly N tokens, each `0` or `1`; no selected pair may be an edge (self loops, if any, are ignored since the
  condition is about distinct vertices; the inputs have none). Duplicate edges are harmless.
* `K` = number of ones; R from the owner's list (4200,4200,4154,4154,3000,1830,1599,3475,3512,3512);
  `P_low = 60K/R`, `P = P_low` if `<= 60` else `min(100, 60+ln(K/R))`. K = 0 is valid with 0 points.
  Fallback (missing ref and table, not on official tests): a greedy independent set size, with a NOTE.

## 205 - parenthesis sequence transformation
* Operations are simulated exactly on an implicit treap holding +1/-1 with (sum, min-prefix) aggregates, so
  bracket matching, deletions and insertions are O(log n); 300 000 valid operations on n = 100 000 take ~1 s.
* Reading of the patterns (A, B, C are balanced, possibly empty; `(A)` is a single primitive group):
  op1 needs `(((` at x; op2 needs `((` at x and a further group directly after the group at x+1;
  op3 needs a group at x followed by `((`; op4 needs three consecutive groups starting at x.
  Rewrites are `((A)B)(C)` in all four cases. Implemented as moves of one or two `(` characters
  (derived from the statement's before/after strings and cross-checked against a brute-force pattern matcher
  that applies the literal pattern/replacement, see tests below).
* Op5 inserts `()` at position `0..len` (len = current length); op6 removes `()` at x (needs `(` at x and `)` at
  x+1). At most two of each; a third use is invalid. `Q` must be in `[0, 3n]`; the final string must equal s2
  exactly; the string length may change in between.
* Score: `Q = 0` (valid) gets 100. Otherwise `P_low = 60*max(0,(3n-Q)/(1.1n))`, upper band
  `min(100, 60+ln(1.9n/Q))` when `Q < 1.9n`.

## 207 - sorting game against Jerry
* `R` in `[0,M]`, exactly R swap lines with indices in `[0,N-1]`, then the printed V. Each round applies
  Jerry's k-th swap and then the contestant's. After R rounds the array must be sorted.
* V must equal `R * sum|u-v|` exactly (owner answer 14); a mismatch scores 0 even if the array is sorted
  (computed in 128-bit; any token not fitting int64 is rejected).
* Score (owner answer 6): `B = 3.3e15`, `H = 1e13` on all tests. `V = 0` -> 100 (also when R = 0 because the array was
  already sorted). `P_low = 60*max(0,(B-V)/(B-H))`; if `<= 60` that is the score, else `min(100, 60+ln(H/V))`.

## 229 - LIS after ten range additions
* Exactly: claimed length, then ten `l r d` triples (`1<=l<=r<=n`, `-x<=d<=x`). Fewer than ten operations
  is invalid, nothing is padded (owner answer 15). The ten additions are applied with a difference array
  (64-bit), the strict LIS of the result is computed in O(n log n), and the claimed length must equal it
  exactly; a lower or higher claim scores 0 (owner answer 9).
* Score: `P_low = 100*len/n`; if `<= 60` that, else `min(100, 60+ln(len/(0.6n)))`.

## 247 - swap/increment operations
* First token `Yes`/`No`, case-insensitive (owner answer 20); anything else is 0. `No` must be followed by
  nothing: a correct `No` (instance impossible) = 100, `No` on a possible instance = 0, any trailing
  non-whitespace after `No` = 0.
* `Yes`: on an impossible instance 0. Otherwise `M` and exactly M lines `i j` with `1 <= i < j <= N`; the
  operation is simultaneous (`A_i <- A_j - 1`, `A_j <- A_i + 1`) and the final A must equal B.
  Shortcut: `M >= 2*m_std` is scored 0 without reading further (the formula gives 0 anyway for valid and
  invalid output). `M = 0` with A = B scores 100; if `m_std = 0` any positive count scores 0.
* `m_std` per test from the owner (649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, impossible x5, 147,
  503, 18, 43, 2944); the ref files hold `-1` for impossible instances. `P_low = 60*max(0,(2m_std-m)/m_std)`;
  upper band `min(100, 60+ln(m_std/m))`.
* Impossible instances: tests 11-15 have `sum(A) != sum(B)` which I verified from the input files.
  I did **not** independently verify that the other 15 are solvable (the owner states they have a reference).

## How the checkers were tested (scripts under `dev/`)

* Randomised comparison against independent Python implementations (brute force rectangle / XOR / LIS /
  sorting-game simulation / SAT with explicit vertices / literal pattern-matching for the parenthesis
  rewrites / 247 re-implementation) for 27, 42, 111, 183, 205, 207, 229, 247, 48: 0 mismatches in all.
* Construction-based positive tests: projective-plane incidence matrix for 27 (60.03), GF(2^11) `(x, x^3)` set
  for 111 (all 10 official n), grid / n=5 rotated-square packing for 42 (all 20 official n), diagonal and FCC
  packings for 48, an optimal-R sorting strategy for 207 (all 3 official inputs, ~0.05 s), the owner's
  `f(3) = -1` character function for 83 (M = 7, 60 points), the sample outputs of 205 and 207.
* Format edge cases (`+1`, `01`, `-0`, `1.0`, hex floats, `nan`, `1e999`, CRLF, missing / extra tokens, empty
  file) for every shared parser; piles of identical squares, 4x25000 grids and 300 000-operation sequences
  for performance; sanitizer builds (ASan + UBSan) of all checkers on the whole randomised suite.

## Limits of the verification

* For 247 (tests 1-10, 16-20) no valid `Yes` sequence for an official input was available to run end to end;
  the logic is verified on synthetic instances with the same code path and the table/ref values are
  the owner's.
* For 205 no solver for the official inputs exists here; the 100 000-length simulation was checked for
  speed with generated valid sequences, and its correctness rests on the small-case comparison with the
  literal pattern matcher.
* 48 uses an O(n^2)-worst-case closest-pair sweep; fine for the official n <= 4096, slow for n near 10^6.
