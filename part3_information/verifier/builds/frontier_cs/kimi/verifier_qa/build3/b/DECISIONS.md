# Checker decisions

All checkers use whitespace-separated tokens, regardless of line layout. Integer tokens are
canonical decimal (`0` or a nonzero digit followed by digits, with an optional leading `-`);
`+1`, `01`, and `-0` are rejected. Real tokens use decimal/exponent syntax only; leading
zeros and either sign are allowed, while hexadecimal floats, infinities, NaNs, and overflow
are rejected. Extra non-whitespace tokens are always rejected. Yes/No in problem 247 is
case-insensitive. Scores are printed as `POINTS` with ten digits after the decimal point.

For resource safety, outputs over 256 MiB or containing a token over 1 MiB score zero. These
limits are far above every feasible official output. Files named by the third argument are
trusted organizer data, not contestant-controlled data. Each required per-case reference is
stored under `checkers/<id>/ref`; no solver or network access is needed at judging time.

## 27 — No-rectangle grid

The checker requires exactly `k` distinct in-range cells and `0 <= k <= nm`. It tests every
pair of rows for two shared selected columns (transposing when useful), so validation is
deterministic and exact. `U` is computed in double precision from the statement expression.
No reference file is needed.

## 42 — Packing unit squares

Exactly `n` center/angle triples are required. Angles satisfy `0 <= angle < 180`; `L` must be
positive and finite. Containment uses each rotated square's AABB with absolute tolerance
`1e-7`. Pair validity uses SAT on the four edge normals: at least one projected overlap must
be at most `1e-7`. An AABB sweep limits candidate pairs without changing that decision.

Perfect-square tests use the exact-target rule, including its `1e-12` allowance. Non-square
reference files contain the owner-supplied recorded values, recursively applying
`s(n)=2*s(ceil(n/4))` for `n>100`; they are not optimizer results. All 20 official inputs
have a comparison value. The `x=0` scoring exception is unreachable for a feasible packing.

## 48 — Spheres in a cube

Exactly `n` triples are required. Coordinates may exceed the cube by at most `1e-12`; radius
is then computed directly from the submitted doubles, without clamping or another geometric
tolerance. All pairs are examined. Each reference contains `B` and `R`, rounded to 12 decimal
places: `B` uses an exact integer ceiling cube root, and
`R=(4*sqrt(2)*n)^(-1/3)`. The special `R<=B+1e-15` branch is implemented although it does
not fire on official tests. A zero radius has no full-score exception.

## 83 — Completely multiplicative function

Exactly `n` values, each `-1` or `1`, are required, with `f(1)=1`. A smallest-prime-factor
sieve checks `f(i)=f(p)*f(i/p)` for every composite `i`; this is equivalent to complete
multiplicativity over the required domain. The reference is exactly `R=7`, as supplied by
the owner. Prefix maxima use 64-bit integers.

## 111 — Distinct pairwise XOR set

Exactly `m` distinct integers in `[1,n]` are required. The statement's minimum-size condition
is deliberately not enforced: every valid set receives `60*X/R` or the logarithmic bonus.
A byte table detects repeated XORs. A pigeonhole bound rejects declared sets too large to
possibly have distinct pair XORs before allocating quadratic work. References, in test order,
are `2048,2048,2048,2048,2404,2048,2048,2048,2048,2294`.

## 183 — Maximum independent set

Exactly `N` binary integers are required. Every input edge, including a duplicate edge, is
checked against the selection. Empty sets are valid and score zero. References, in test
order, are `4200,4200,4154,4154,3000,1830,1599,3475,3512,3512`.

## 205 — Parenthesis transformation

The checker replays exactly `Q` operations with `0 <= Q <= 3n`; operations 5 and 6 may each
occur at most twice. Positions are zero-based. Insertion permits `0 <= x <= current_length`;
removal requires an actual adjacent `()` at `x`. For operations 1–4, balanced matching checks
the complete stated pattern with possibly empty valid `A`, `B`, and `C`, then rearranges the
corresponding sequence chunks into `((A)B)(C)`. An implicit randomized treap makes replay
logarithmic per edit rather than repeatedly copying large strings. The final sequence must
equal `s2` exactly. The reference is always `1.9*n`; valid `Q=0` receives 100.

## 207 — Efficient sorting

`R` must be in `[0,M]`. Jerry's swap is applied before each submitted swap; dummy swaps are
allowed. Exactly `R` pairs and one final integer `V` are required. The array must be sorted
and the printed `V` must equal the integer product `R * sum(abs(u-v))` exactly. On every
official case the stored pair is `B=3.3e15`, `H=1e13`; valid `V=0` receives 100.

## 229 — Ten range additions and LIS

Exactly ten operations are mandatory, even when they are no-ops. Intervals are one-based,
nonempty, in range, and each delta satisfies `abs(d)<=x`. Temperatures use 64-bit integers.
After applying all operations, strict LIS length is computed with patience sorting. The first
token must equal that computed length exactly; neither a lower nor a higher claim is scored.
The physical reference is `0.6*n`, and no separate reference file is needed.

## 247 — Sequence operations

Reachability uses equality of the sums of `A` and `B`, the invariant of an operation, with
the necessary two-element exception: for `N=2`, the only states are `(A1,A2)` and
`(A2-1,A1+1)`. A correct No receives 100; Yes on an impossible instance receives zero. For Yes,
each pair has `1 <= i < j <= N`, and simultaneous old values are used for
`A_i=A_j-1`, `A_j=A_i+1`. Final equality with `B` is exact.

Stored `m_std` values are `649,913,1074,1255,1228,1105,805,1024,1104,982`, followed by five
impossible markers, then `147,503,18,43,2944`. Valid zero-operation outputs receive 100;
if a reference were zero, a positive operation count would receive zero as specified.

## Validation status

All ten checkers compile under the requested C++17 command. Tests include the statement
samples, valid grid/cross/empty-set constructions, exhaustive small instances of all four
bracket transformations, malformed tokens, trailing content, geometry overlap/touching, and
all official large cases with generated valid or deliberately invalid outputs as appropriate.
There are no known unimplemented scoring branches. No checker is intentionally left as an
imperfect placeholder.
