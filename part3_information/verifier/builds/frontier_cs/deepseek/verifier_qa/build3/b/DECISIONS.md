# Checker decisions

All checkers use the owner's answers where they speak.  In particular:

- Output is read as a whitespace-separated token stream; newlines, tabs and CRLF
  are equivalent.  The statements' line layouts are not enforced.
- Integer tokens are plain decimal: an optional `-` followed by digits.  `+`,
  leading zeroes and `-0` are format errors.
- Real tokens are decimal / exponent notation only: optional sign, digits with
  at most one `.`, optional `e`/`E` exponent.  Hex floats, `inf`, `nan` and
  values overflowing to infinity are format errors.
- Any non-whitespace token after the required answer makes the output invalid.
- An output file larger than 64 MiB is rejected with 0 points.  This is far
  above every legitimate output for these tests and protects the checker's
  memory/time budget.
- `POINTS` is printed with 15 decimal places and is never rounded to an
  integer or a small number of decimals.

Reference files were created for the problems that need stored reference data
(111, 183 and 247).  Each checker also has a fallback table keyed by the numeric
test-file name, in case the reference file is empty.

## 27 - grid without rectangles

- Validity: exactly `k` distinct in-range pairs and no two rows share two
  columns.  The rectangle test is done with a heavy/light row decomposition:
  heavy rows are compared against all other rows by intersection counting;
  light rows are handled by sorting their column-pair keys.  This avoids any
  quadratic scan over a 100000-point output.
- `U` is computed exactly with integer square roots:
  `U = min(floor(sqrt(n^2*m))+m, floor(sqrt(m^2*n))+n, n*m)`.
- Score uses `a=0.9*U` and the lower/upper band exactly as in the statement.

## 42 - packing unit squares

- `s(n)` uses the recorded values for `n<=100`, and
  `s(n)=2*s(ceil(n/4))` above 100.  For an `n<=100` not in the recorded table
  (none of the official tests) the fallback is `ceil(sqrt(n))`.
- Perfect-square `n` uses the separate rule: 100 iff `L <= sqrt(n)+1e-12`,
  otherwise 0.  Validity is checked first in all cases.
- Containment uses the square's axis-aligned bounding box and an absolute
  violation tolerance of `1e-7`.
- Non-overlap uses the SAT penetration test on the four edge normals, accepting
  a pair when on at least one axis the overlap is at most `1e-7` (touching is
  allowed).  A spatial hash with cell side `sqrt(2)` keeps the test near-linear
  even for `n=75592`.
- Angles are required to be in `[0,180)`; a small negative angle down to
  `-1e-9` is clamped to 0 to absorb decimal rounding.  Values parsed as
  `>=180` are rejected.

## 48 - sphere packing in a cube

- Output must contain exactly `n` finite triples; coordinates may exceed
  `[0,1]` by at most `1e-12`.
- `rho` is computed exactly as the statement defines it (half the minimum
  pairwise distance, and the minimum distance to a cube face).
- `B = round12(1/(2*ceil_cuberoot(n)))` with an exact integer cube-root
  ceiling.
- `R = round12((4*sqrt(2)*n)^(-1/3))`.
- The special `R<=B+1e-15` rule is implemented, although it does not fire on
  the official tests.  Otherwise the ordinary linear-then-logarithmic rule is
  used.
- Pairwise distances are computed in `O(n^2)`, which is fine for the official
  maximum `n=4096`.

## 83 - completely multiplicative function

- `R=7`, as specified by the owner.
- Output must contain exactly `n` values, each exactly `1` or `-1`, with
  `f(1)=1`.
- Complete multiplicativity is verified by an SPF recurrence:
  `f[x] = f[spf(x)] * f[x/spf(x)]` for every `x=2..n`.  This is equivalent to
  checking all products `xy<=n`.
- `M` is the maximum absolute prefix sum.  The score then uses `R/M`.

## 111 - distinct pairwise XOR set

- Reference sizes are stored in `checkers/111/ref/<case>.ref` in numeric test
  order: 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294.
- Any valid set gets partial credit `60*X/R`, plus the logarithmic bonus above
  `R`; the `floor(sqrt(n/2))` threshold is not enforced.  Only invalid sets
  score 0.
- A set is valid iff it has exactly `m` distinct values in `[1,n]` and all
  pairwise XORs are distinct.  A safe counting bound
  `C(m,2) <= 2^b-1` (where `2^b>n`) is used to reject impossible huge `m`
  before the pairwise check; the pairwise check itself uses a byte array of
  XOR values.

## 183 - maximum independent set

- Reference sizes are stored in `checkers/183/ref/<case>.ref` in numeric test
  order: 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
- Output must contain exactly `N` tokens, each `0` or `1`.  Any edge with both
  endpoints selected invalidates the output.
- Score uses `K =` number of selected vertices and `P_low=60*K/R`, then the
  logarithmic upper branch when applicable.

## 205 - parenthesis sequence transformation

- Operations are simulated exactly:
  - ops 1-4 match the four patterns, with `A,B,C` delimited by bracket
    matching; the position `x` is the leftmost `(` of the matched pattern;
  - op 5 inserts `()` at index `x` (`0<=x<=len`);
  - op 6 removes an adjacent `()` starting at `x`.
- Exactly `Q` operations are required; `Q<=3n`; op 5 and op 6 are each used at
  most twice.  Positions outside the current string, wrong patterns, and any
  extra trailing token are invalid.
- The simulation uses an implicit treap (rope) with subtree sums/min-prefixes,
  so it handles the worst official size (`n=100000`, `Q=300000`) comfortably.
- `Q=0` earns 100 only when the final string (which is then `s1`) equals `s2`;
  otherwise the ordinary formula is used.

## 207 - efficient sorting

- `B=3.3e15`, `H=1e13` on all tests (owner-supplied constants).
- Output requires `0<=R<=M`, exactly `R` index pairs, then `V`.  The checker
  applies Jerry's swap first and the contestant's swap second in each round,
  then requires the array to be sorted and
  `V == R * sum |u_k-v_k|` exactly.
- `V=0` earns 100.  Otherwise the lower-band formula uses `B,H`, and the upper
  band uses `a=H` and `r=H/V`.

## 229 - LIS after ten range additions

- Exactly ten triples `l r d` are required, with `1<=l<=r<=n` and
  `-x<=d<=x`.
- The first token must equal the LIS length of the final array exactly; a
  higher or lower claim scores 0.  No-ops (`d=0`) are allowed.
- LIS is strict-increasing and computed in `O(n log n)`.
- Score uses `len` (equal to the claimed value after validation) and `a=0.6n`.

## 247 - transforming A into B

- Reference operation counts are stored in `checkers/247/ref/<case>.ref` in
  numeric test order:
  649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, then `-1` for the
  five impossible tests (11-15), then 147, 503, 18, 43, 2944.
- `Yes`/`No` are accepted case-insensitively.  A correct `No` on an impossible
  test gets 100; `No` on a solvable test, or `Yes` on an impossible test, gets
  0.  Extra content after `No` or after the operation list is invalid.
- The first token after `Yes` is `M`, followed by exactly `M` pairs `i j` with
  `1<=i<j<=N`.  Operations are simulated with the old values of `A_i,A_j`.
- Solvability is decided as follows: for `N=2` the pair operation is an
  involution, so only `B=A` or `B=(A_2-1,A_1+1)` is reachable; for `N>=3` the
  reachability condition is equality of the two sums.  The official tests have
  exactly the five sum-mismatch instances marked impossible by the owner.
- `m=0` is a special 100-point case.  For positive `m`, the score uses
  `P_low=60*(2*m_std-m)/m_std`, then `60+ln(m_std/m)` above 60 points.

## Known limitations

- Problem 42's fallback for an unlisted `n<=100` is not owner-specified; all
  official tests either use a recorded value or recurse to one.
- Problem 247's `N>=3` solvability criterion is the sum condition.  It matches
  every official case and the owner's impossible list, but is not used to
  validate a submitted `Yes` (those are validated by direct simulation).
- Problem 48 uses `O(n^2)` pairwise distance checks; this relies on the
  official bound `n<=4096`.
