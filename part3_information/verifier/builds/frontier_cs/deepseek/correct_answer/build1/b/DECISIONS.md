# Checker decisions

All checkers are self-contained C++17 programs (`checkers/<id>/check.cpp`).  They
read tokens with a fixed-size streaming scanner, reject non-finite / malformed
numbers, and reject trailing non-whitespace tokens.  A checker never trusts the
claimed objective value when it can recompute it.  Every checker prints only the
final `POINTS <x>` line.

Reference files live in `checkers/<id>/ref/<case>.ref`.  Where no reference is
needed the checker ignores the third argument.

## 27 — maximum rectangle-free point set

No reference file is used.  Parsing requires exactly `k` coordinate pairs after
the first integer.  Coordinates must be in range, pairs distinct, and `k <= n*m`.
Rectangles are detected with a heavy/light row split:

* rows with at most 120 points generate all column pairs, sorted and checked for
  duplicates;
* rows with more than 120 points are compared against every row by marking their
  columns.

This is exact and runs in about `O(k^2/B + kB)` with `B=120` for `k <= 1e5`
(about 8e7 elementary steps in the worst case).  `U` is
computed in `long double` as in the statement and the score follows the
lower-band / logarithmic upper-band rule literally.

## 42 — packing unit squares (rotated)

No reference file is used.  For non-square `n`, `s(n)` uses an embedded table for
`n <= 100`, and `s(n)=2*s(ceil(n/4))` for larger `n`, exactly as the statement
specifies.  The table entries for `n <= 100` are the side lengths produced by the
supplied reference solver (mostly `ceil(sqrt(n))`; `n=5` is `2.999502`).  For
square `n` the separate exact-target rule is used (`100` iff `L <= sqrt(n)+1e-12`).

Geometry uses `eps = 1e-7`.  Containment uses the exact rotated-square bounding
half-extent `0.5*(|cos|+|sin|)`.  Pair separation uses the separating-axis test
with the four edge normals (two per square).  To avoid `O(n^2)` on large tests,
squares are put into a grid of cell size `0.5`; two centres in one cell are
necessarily closer than 1 and therefore imply overlap, so a second centre in the
same cell is rejected immediately.  Only the 7x7 neighbouring cells can have
overlapping bounding boxes, so each square is tested against at most 48 others.
Angles are accepted in `[-1e-7, 180+1e-7]` and normalized into `[0,180)` (this is
slightly lenient at the 180-degree boundary).  A claimed `L > 1e15` is scored as
zero immediately; its maximum possible score is below `1e-12`.

## 48 — sphere packing in a cube

`ref/<case>.ref` stores `B R`.  `B` is the grid baseline
`1/(2*ceil(cuberoot(n)))` (the minimum possible max grid dimension).  `R` was
obtained by running the supplied reference solver and evaluating the statement's
`r(C)` formula on its centres in double precision.  The checker recomputes `B`
itself as a fallback.  Coordinates are accepted within `1e-12` of `[0,1]` and
clamped into the cube.  `r(C)` is computed exactly as in the statement; the
`R <= B + 1e-15` special branch and its absolute `1e-18` tolerance are applied
literally.  Because `R` is the evaluated radius of the reference output, packs
whose radius is (numerically) equal to the baseline are in the strict special
branch.

## 83 — completely multiplicative ±1 function

`ref/1.ref` contains `R = 48`, the maximum absolute prefix sum produced by the
supplied reference solver on the single `n=10^6` test.  The checker requires
exactly `n` values, each `+1` or `-1`, `f(1)=1`, and verifies
`f(i)=f(spf(i))*f(i/spf(i))` for all `i`, which is equivalent to complete
multiplicativity on the domain.  It then computes `M` itself and applies the
statement's ratio rule.  The 83 statement literally writes `r=x/a` in the upper
branch, but this is inconsistent with its own lower band `60*R/x` and with every
other minimisation problem in this set; we use the continuous, intended
improvement factor `r=R/x` (so a smaller `M` scores above 60).

## 111 — distinct pairwise XOR set

`ref/<case>.ref` stores the reference set size.  The checker enforces both stated
validity conditions: pairwise XORs are distinct and `m >= floor(sqrt(n/2))`.
Impossible-size inputs are rejected by the counting bound
`C(m,2) <= 2^bits-1`; the pairwise test uses a byte array over the XOR value
range, so it is `O(m^2)` with `m = O(sqrt(n))`.

For `n=8388608` the supplied reference solver emits 2047 values, one short of
the required 2048.  We constructed and verified a valid 2048-element set (the
GF(2^12) cubic construction `x -> (x<<12) xor x^3`, for `x=0..2047`, XORed with
1 to remove zero) and stored `R=2048`.  Consequently the supplied reference
output for that single test is invalid under the statement and scores 0.

## 183 — maximum independent set

`ref/<case>.ref` stores `R`, the size of the independent set produced by the
supplied reference solver.  The checker requires exactly `N` tokens, each 0/1,
and verifies every input edge.  `K` and the score are recomputed.

## 205 — parenthesis transformations

No reference file is used.  The string is stored in an implicit treap (rope) with
subtree sums and minimum prefixes, which supports `O(log n)` position lookup,
matching-close lookup, insert and erase.  The four structural operations are
implemented as the equivalent single-parenthesis moves:

* op1: move the first `(` to just after the close of the second child;
* op2: move the first child of the second node to the start of the `C` suffix;
* op3: move the inner `(` to the front, then the former outer `(` before `C`;
* op4: move the `(` of the second sibling to the front.

These equivalences were fuzz-tested against a literal pattern-matching
implementation.  Op5/Op6 are limited to two uses each, `Q <= 3n`, and all
positions must be in range.  The final rope string must equal `s2` exactly.
`Q=0` is valid only when `s1==s2` and then receives 100.

## 207 — sorting game

`ref/<case>.ref` stores `B H`.  `H` is the `V` output of the supplied reference
solver after validating that its swap sequence indeed sorts the array.  `B` is a
deterministic baseline computed offline with the same game simulation but a
deliberately naive choice: use the minimum feasible number of rounds and, each
round, fix the first currently mismatched position (swapping it with the current
position of its target element).  That baseline sorts and has `B > H` on all
three tests.  The checker simulates the contestant's rounds, requires the array
to end sorted, and requires the printed `V` to equal `R * sum |u-v|`.

## 229 — LIS after ten range additions

No reference file is used.  The checker requires exactly ten valid triples
(`1<=l<=r<=n`, `-x<=d<=x`).  It applies the additions and computes the strict LIS
in `O(n log n)`.  The first output line is accepted as a syntactically valid
integer but is not used: the statement's physical objective is the LIS after the
ten submitted operations, which the checker recomputes.  The supplied reference
solver's first line is a heuristic estimate and can differ from the achieved LIS.

## 247 — make A equal to B

`ref/<case>.ref` stores `1 m_std` for reachable cases and `0 0` otherwise.  The
checker uses a complete reachability characterisation:

* `N=2`: the only transition is `(a,b) -> (b-1,a+1)` and it is an involution, so
  reachable states are exactly `A` and that one image;
* `N>=3`: reachable iff `sum(A)==sum(B)`.  The four operations
  `(a,b),(a,c),(b,c),(a,c)` translate any triple by `(+1,-1,0)`; with a third
  index these pure translations generate every integer vector of sum zero.

A `No` is scored 100 exactly when the input is unreachable; a `Yes` is validated
by simulating the submitted `(i,j)` pairs (with `1<=i<j<=N`) and comparing the
final array with `B`.  `m_std` is the operation count of a standard constructive
solution: four operations per unit transfer, i.e. `4*sum(max(0,B_i-A_i))`, except
for test 18 where the supplied reference solver gives a valid 13-operation
sequence (used instead).  These reference sequences were generated and verified
offline.  To bound adversarial output, a claimed `M > 10^7` is rejected as invalid
(the official tests use far smaller sequences).  Note: the supplied reference solver emits `No` for several equal-sum
`N>=3` tests that are in fact reachable; under the statement those answers are
wrong and our checker scores them 0.

## Known limitations / judgement calls

* 42: the `n<=100` "recorded" comparison values are not present in the input, so
  we use the supplied reference solver's values; larger `n` follow the statement's
  recurrence exactly.
* 48: `B` and `R` were generated by us as described; `R` is the double-precision
  radius of the reference centres, which makes the `R <= B` special branch very
  sensitive to the `1e-18` tolerance.
* 111: the supplied reference solver is one element short for `n=8388608`; we use
  a verified 2048-element set as the reference size.
* 247: the supplied reference solver has false-negative `No` answers for several
  reachable sum-equal tests.  We follow the mathematically complete reachability
  condition and use our own constructive `m_std` where the reference solver does
  not provide a valid sequence.
