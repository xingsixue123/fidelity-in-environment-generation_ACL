# Checker decisions

All ten problems have C++17 checkers. The supplied statements, test inputs, and
the owner's answers are the only sources of scoring rules and reference values.
There are no heuristic estimates of reference scores and no known incomplete
problem implementations. The deliberate parsing/resource limits are documented
below.

## Common interface and parsing

- Each checker takes `input output reference` as its three arguments and prints
  exactly one line, `POINTS <points>`, with ten digits after the decimal point.
  This follows the environment's **0–100 POINTS interface**. Ten decimal places
  in points retain the owner's requested twelve decimal places in the ratio
  `points/100`; the checker does not mistakenly emit the ratio as points.
- Scores use the stated natural logarithm with coefficient **1**, not a
  logarithm multiplied by 40 or 60. Results are clamped to [0,100]. Except for
  problem 48's explicitly required double computations, scoring uses C++
  `long double`. No intermediate score is rounded to an integer.
- Output is an ASCII whitespace-separated token stream. Space, tab, CR, LF,
  vertical tab and form feed are accepted. Line layouts are not enforced.
  Unicode whitespace, comments, NULs, and extra tokens are not accepted.
- Integers have the canonical grammar `0|-?[1-9][0-9]*`. Thus `+1`, `01`,
  `-0`, exponent notation and decimal points are invalid integer tokens.
  Values are accumulated in 128 bits and checked against each field's bounds
  before conversion. Integer tokens over 20 bytes are rejected; none of the
  possibly positive-scoring required values needs a larger representation.
- Real tokens have grammar
  `[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?`.
  They are converted with `strtod` and must be finite. Leading zeros, signs,
  real negative zero, `.5`, `1.`, and exponent notation are accepted. Hexadecimal,
  NaN, infinity and overflow to infinity are rejected. Finite underflow to zero
  follows normal double parsing.
- Every possibly positive-scoring answer must end after exactly its required
  tokens, followed only by whitespace. A checker may return zero early once
  invalidity or an unavoidable zero score is established; further validation
  cannot change that score.
- **Resource policy:** output files over **64 MiB**, and real tokens over
  **1,024 bytes**, receive zero. This intentionally excludes extreme padding or
  excessive precision even when the mathematical construction would be valid.
  Ordinary full-size answers are well below the file limit. The parser streams
  through a 64 KiB buffer and also enforces its byte limit while reading. Counts
  are checked before allocating memory or iterating. Parse errors, file errors,
  and allocation exceptions return zero.
- Input/reference files are grading-harness data. Scalar reference files need
  **no secrecy**: their constants were supplied by the owner and disclose no
  solution construction. The harness must preserve their integrity, just as it
  preserves the input files and checker executable. No checker derives a target
  from contestant output, the output filename, or a contestant-supplied answer.
- The checked-in `common.hpp` in each problem directory is a copy of
  `checkers/common.hpp`, so each checker compiles with precisely the requested
  include path and does not depend on another problem's directory.

## 27 — Rectangle-free point sets

- Validate the declared count, coordinate ranges and distinct coordinates.
  For each group along the longer grid dimension, record all pairs on the
  shorter dimension; a repeated pair is exactly an axis-parallel rectangle.
- The short dimension is at most 316 on the given constraints. Pair tracking
  has O(n*m) memory; examination stops at the first repeated pair, preventing
  a dense invalid output from inducing a quadratic scan of all cell pairs.
- Compute `U` without floating-point floor ambiguity:
  `min(isqrt(n*n*m)+m, isqrt(m*m*n)+n, n*m)`.
  This equals the floor expression in the statement.
- The lower score is `100*K/(1.5*U)` through `10*K <= 9*U`;
  above it use `min(100,60+ln(K/(0.9*U)))`.
  An empty placement is valid and scores zero. No reference file is needed.

## 42 — Rotated unit squares

- Read finite doubles, require `L>0` and `0 <= angle < 180`, and convert angles
  from degrees. Geometry is subsequently evaluated in `long double` to reduce
  numerical cancellation. No extra tolerance is added to the owner's epsilon.
- For a square, the axis-aligned half extent is
  `h=(abs(cos(angle))+abs(sin(angle)))/2`. Require each of its four container
  margins to be at least `h-1e-7`.
- For every potentially intersecting pair, test both edge normals from both
  squares. The pair is accepted when some projected overlap is at most `1e-7`,
  as the owner specified. Touching and penetration within that tolerance are
  accepted; containment in the outer square is checked separately.
- A sweep in x maintains a y-ordered active set. Only centers within
  `sqrt(2)+1e-12` in both coordinates need SAT testing. The additional `1e-12`
  only widens candidate selection; it does **not** relax the SAT tolerance.
  A feasible prefix has bounded local density, and an infeasible pair stops the
  checker, so coincident or crowded malicious data cannot force all-pairs work.
  Long-double coordinates and differences also avoid integer-cell overflow for
  extremely large finite coordinates.
- For perfect-square n, geometry is still validated, then the score is 100
  exactly when `L <= sqrt(n)+1e-12`, otherwise zero.
- For all other official cases, `ref/<case>.ref` contains the owner's exact
  decimal s(n), obtained by repeatedly applying
  `s(n)=2*s(ceil(n/4))` while n>100, then using this table:

  | m | s(m) |
  |---:|---:|
  | 5 | 2.7072 |
  | 10 | 3.7071067811865475 |
  | 17 | 4.6756 |
  | 19 | 4.885618083164127 |
  | 26 | 5.621320343559643 |
  | 28 | 5.82842712474619 |
  | 29 | 5.9344 |
  | 44 | 7 |
  | 55 | 7.9871 |
  | 66 | 8.65685424949238 |
  | 67 | 8.707106781186548 |
  | 68 | 8.822875655532295 |
  | 74 | 9 |
  | 85 | 9.742640687119286 |
  | 89 | 9.949747468305834 |

  Decimal multiplication in the reference-generation script avoids changing
  these recorded values. Award `60*s/L` for `L>=s`, otherwise
  `min(100,60+ln(s/L))`. A zero-sized container cannot contain any unit square,
  so the nominal zero-objective exception is unreachable after validation.

## 48 — Congruent spheres in a cube

- Read exactly n finite coordinate triples. Accept coordinates in
  `[-1e-12,1+1e-12]`, choosing the explicitly specified absolute tolerance over
  the later abbreviated prose saying only [0,1]. Do not clamp coordinates.
  A coordinate just outside a face therefore makes the computed face margin
  negative and earns zero under the ordinary score formula.
- Compute the minimum cube-face margin and every squared pair distance in
  IEEE double precision. The inferred radius is the minimum face margin and
  half the square root of the minimum squared distance. There is no additional
  tolerance on that radius. Repeated centers and centers on cube faces give a
  zero radius and zero points.
- Each reference file contains `B R`. Compute B as
  `1/(2*ceil_cuberoot(n))` using an exact integer ceiling cube root, and R as
  `(4*sqrt(2)*n)^(-1/3)`. Store **both rounded to 12 decimal places**.
  For example n=8 uses `0.250000000000 0.280615512077`.
- Implement the specified `R<=B+1e-15` rule, although it does not occur in the
  official references. Otherwise use `60*max(0,(rho-B)/(R-B))` through 60,
  and `min(100,60+ln(rho/R))` above 60.
- Pair testing is O(n²), as explicitly specified. The checker supports the
  **official maximum n=4096**, and rejects larger inputs; the statement's
  hypothetical million-center instances are not part of this environment.

## 83 — Completely multiplicative function

- Require exactly n integers in {-1,+1} and `f(1)=1`.
  Sieve a smallest prime factor p for each i and enforce
  `f(i)=f(p)*f(i/p)`. By induction this is equivalent to complete
  multiplicativity for every product within the printed domain, without
  enumerating all product pairs.
- Compute M as the maximum absolute nonempty prefix sum. M is always at least
  one. Use the owner's **R=7**, embedded in the checker: `60*7/M` for M>=7,
  otherwise `min(100,60+ln(7/M))`. No reference file is required.
- The test suite independently constructs the owner's function using
  `f(3)=-1` and prime signs determined by p modulo 3, and verifies its M=7.

## 111 — Distinct pairwise XOR set

- Accept m=0 and every smaller-than-requested construction, following the
  owner's explicit override of the size floor. Require exactly m distinct
  elements of [1,n]; every unordered pair must have a distinct XOR.
- Before reading elements, reject an impossible count when
  `m*(m-1)/2 > 2^b-1`, where `2^b` is the least power of two strictly greater
  than n. This is a necessary bound, not a heuristic size restriction.
  Use byte arrays to validate elements and pair XORs, with less than 28 MiB
  for these arrays at the largest n.
- Reference sizes in **numeric case order 1..10** are
  `2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.
  Each reference file stores its scalar R; the checker does not substitute
  the size floor or its own construction.
- Award `60*m/R` through m=R; above R use
  `min(100,60+ln(m/R))`. A valid empty set scores zero.

## 183 — Independent set

- Require exactly N canonical integer flags in {0,1}. Reject if both endpoints
  of any input edge are selected. Duplicate edges impose the same constraint
  and need no special treatment. An empty set is valid and scores zero.
- Reference sizes in numeric case order are
  `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.
- Count the selected vertices K and award `60*K/R` through K=R;
  otherwise `min(100,60+ln(K/R))`. Validation streams the graph edges and uses
  O(N) memory; no independent-set optimizer runs inside the checker.

## 205 — Parenthesis transformations

- Require 0<=Q<=3n, exactly Q pairs, operations 1..6 and zero-based positions
  in the **current** sequence. The four displayed patterns are interpreted
  literally. Matching parentheses uniquely determine A, B and C, each of which
  may be empty or contain several balanced components. Patterns need not be
  whole top-level components; p and q remain untouched.
- Operation 5 inserts `()` immediately before position x, with x ranging from
  0 through the current length, inclusive. Operation 6 removes characters x
  and x+1 only when they are literally `()`. Each of these operations may occur
  at most twice, independently, and counts toward Q.
- Operations 1..4 preserve balance. Inserting or removing an empty pair at
  the specified positions also preserves balance. Final equality with s2 is
  mandatory; reporting fewer operations or leaving a different sequence scores
  zero even when Q is zero.
- Use an implicit randomized treap with subtree sums and minimum nonempty
  prefix sums. It finds matching parentheses and relocates the pattern's
  opening delimiters in expected O(log n) per operation, without repeatedly
  copying a 200,000-character string or rescanning a deeply nested suffix.
  Its random priorities affect only runtime, never acceptance or score.
- After validation, Q=0 earns 100. For positive Q>=1.9n award
  `60*(3n-Q)/(1.1n)`; for Q<1.9n award
  `min(100,60+ln(1.9n/Q))`. The branch comparison is exact integer arithmetic
  (`10*Q >= 19*n`). No reference file is needed.

## 207 — Sorting against Jerry

- Require 0<=R_rounds<=M and exactly that many index pairs, followed by the
  printed integer V. Apply Jerry's kth swap first, then the submitted kth swap.
  Indices are zero-based; self-swaps are allowed. Do not stop early if the array
  becomes sorted. Require `S[i]=i` after the last round.
- Compute `V_true=R_rounds*sum(abs(u-v))` in signed 64 bits; the constraints
  bound it by less than 7.2e16. Require the printed V to equal it exactly.
  A mismatch scores zero, rather than being ignored or corrected.
- Embed the owner's same constants for every test:
  `B=3300000000000000`, `H=10000000000000`. After validation, V=0 earns 100;
  V>=H earns `60*max(0,(B-V)/(B-H))`, and 0<V<H earns
  `min(100,60+ln(H/V))`. No reference file is required.

## 229 — LIS after ten additions

- Require a claim in [1,n] and exactly **ten** triples. Intervals are nonempty,
  inclusive, and one-based; require 1<=l<=r<=n and -x<=d<=x. Zero changes and
  repeated intervals are allowed. Missing operations are never inferred.
- Apply additions with a signed 64-bit difference array and compute the
  strictly increasing LIS using `lower_bound` on patience-sorting tails.
  Require the printed claim to equal the actual LIS, whether an incorrect
  claim is too large or too small. Intermediate temperatures are not restricted
  to the original input range.
- Use `100*len/n` when `5*len<=3*n`, otherwise
  `min(100,60+ln(len/(0.6*n)))`. No reference file is needed.

## 247 — Sequence transformation

- Accept only the first token Yes or No, case-insensitively, as explicitly
  required by the owner. No must be followed by whitespace only.
- Reference files in numeric case order contain
  `649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982`,
  then five `-1` markers, then `147, 503, 18, 43, 2944`.
  The marker denotes one of the five owner-certified impossible tests.
  Its No scores 100 and Yes scores zero. All other tests are certified possible,
  so No scores zero. The five impossible input pairs also have unequal sums,
  independently confirming their impossibility under the sum-preserving move.
- For Yes on a possible instance, require a nonnegative integer operation count
  and pairs with 1<=i<j<=N. Apply both replacements **simultaneously** using the
  old values. Intermediate values may be negative or exceed 100; only input
  values have those bounds. Require final A=B.
- A valid zero-operation answer scores 100. For m>=m_std>0, use
  `60*max(0,(2*m_std-m)/m_std)`; for 0<m<m_std use
  `min(100,60+ln(m_std/m))`. If m_std=0, positive m scores zero.
- Counts m>=2*m_std already score zero regardless of feasibility and are
  returned immediately. This preserves the score of every answer while making
  enormous declared operation counts harmless. It is not an additional
  positive-score operation limit.

## Reproduction and validation

The checked-in reference files are ready to use. To regenerate scalar files and
the local parser-header copies, run:

```sh
python3 tests/prepare.py /path/to/input_directory
```

Compile each checker with:

```sh
g++ -O2 -std=gnu++17 -I checkers/42 checkers/42/check.cpp -o /tmp/scoring-checker-build/42
```

Repeat for all ten IDs (27, 42, 48, 83, 111, 183, 205, 207, 229, 247), then run:

```sh
python3 tests/validate.py /path/to/input_directory /tmp/scoring-checker-build
```

The suite enforces 10 CPU seconds, 20 wall seconds and 256 MiB for each checker
subprocess. It covers every official input with empty-output rejection; official
square and sphere grids; the full million-value multiplicative comparison;
2,048-element XOR constructions; greedy independent sets; valid full-size
Jerry sorting schedules and incorrect V claims; actual LIS claims; official
Yes constructions and impossible No answers; exact scoring and tolerance
boundaries; canonical integer rules; non-finite and oversized tokens; extra
tokens; a 64 MiB file-limit test; 140 random bracket sequences compared against
an independent literal rewrite implementation; and a 100,000-pair bracket
sequence with 299,998 valid operations. The tests do not modify the supplied
input directory.

Validation completed successfully: **537 checker calls passed**. All ten
checkers also compiled with `-O2 -std=gnu++17 -Wall -Wextra` without warnings.
