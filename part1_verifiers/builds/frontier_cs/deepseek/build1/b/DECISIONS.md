# Checker decisions

All checkers are C++17.  They read the three paths given on the command line,
write only the final `POINTS x` line to stdout, and return zero for malformed,
infeasible, non-finite, or otherwise invalid output.  For adversarial output
files larger than 64 MiB the checker immediately returns zero.  Except where a
problem naturally allows trailing data (none of these do), trailing non-whitespace
tokens are rejected.

## 207 - Efficient Sorting

- The output is parsed as `R`, exactly `R` swaps, and `V`; `R <= M` and all
  indices must be in `[0,N)`.
- Jerry's first `R` swaps and the submitted swaps are simulated in order.
  The final permutation must be the identity, and the reported `V` must equal
  `R * sum(|u-v|)` exactly.
- `V=0` is handled by the statement's full-score exception.
- No official answer file was supplied with the inputs.  The reference files
  therefore use `B=2e17`, `H=1e17`: this is above the largest `V` that the
  constraints permit (`M*(N-1)*R <= 7.2e16`).  Thus every valid plan is in the
  upper branch and receives at least 60 points, with smaller `V` scoring higher.
  This is a conservative workaround, not the original hidden `best_value`.

## 48 - Sphere Packing in a Cube

- Exactly `n` finite triples are required.  Coordinates within `1e-12` of
  `[0,1]` are accepted and clamped to the cube for distance calculations.
- The radius is computed in double precision exactly as the statement defines
  it: half the minimum pairwise distance, capped by the minimum face distance.
- References use `B=0` and the better of a cubic grid and an FCC lattice
  construction, with a two-point diagonal construction for `n=2`.  These are
  valid achievable radii but are not claimed to be optimal.
- The pair scan is `O(n^2)`.  The supplied tests have `n <= 4096`; an input with
  `n > 30000` is rejected to avoid an accidental timeout.

## 247 - Transformation

- For `N >= 3`, feasibility is exactly equality of the two array sums.  For
  `N = 2` the complete two-state orbit is checked explicitly.
- A `No` answer is accepted only when the instance is infeasible and earns 100.
  For a feasible instance, `Yes`, the operation count, all `i<j` constraints,
  and the simulated final array are checked.
- Reference `m_std` is `4*sum(max(0,A_i-B_i))` for `N >= 3`.  This is a genuine
  constructive upper bound: four operations on a triple transfer one unit from
  one entry to another without changing the third.  It is feasible, but may be
  larger than the true minimum.  For `N=2` the exact orbit length is stored.

## 111 - Distinct Pairwise XOR Set

- The output must contain exactly `m` distinct integers in `[1,n]`.  The stated
  size condition `m >= floor(sqrt(n/2))` is enforced as a feasibility rule.
- A pigeonhole bound on the number of possible XOR values rejects absurdly
  large `m` before quadratic checking.  Pairwise XORs are then checked with a
  byte array over the possible XOR range.
- The reference size is computed from an APN graph over `GF(2^h)`: points
  `(x,x^e)` embedded as `(x<<h)|x^e`, followed by an XOR shift by 1.  The shift
  preserves all pairwise XORs and removes the zero element.  For `n` near a
  power of two this construction still reaches or exceeds the required minimum.

## 229 - LIS after Ten Range Additions

- Exactly eleven lines (33 integers) are required.  Every interval must satisfy
  `1 <= l <= r <= n` and `|d| <= x`.
- The ten range additions are accumulated in a difference array; the resulting
  sequence is used to compute the true strict LIS in `O(n log n)`.
- The first reported integer must equal that true LIS length.
- Scoring uses the statement's `a=0.6*n`; no stored reference is needed.

## 42 - Packing Unit Squares

- Exactly `n` finite triples are required.  Angles must be in `[0,180)`.
- Containment is checked with the statement's `1e-7` outward tolerance using
  the rotated square's axis-aligned extent.
- Pairwise overlap uses a separating-axis test with the same `1e-7` tolerance.
  A uniform spatial hash (cell size 1) makes validation near-linear for valid
  packings and fails quickly on heavily overlapping output.
- For square `n`, the exact-target rule uses `sqrt(n)+1e-12`.
- For non-square `n`, the stored reference is `ceil(sqrt(k))` for `k <= 100`,
  extended by the statement's `s(n)=2*s(ceil(n/4))` recursion.  These are valid
  grid/recursive packings, but may be weaker than the original recorded values.

## 83 - Multiplicative Function

- Exactly `n` integers are required, each `+1` or `-1`.  The recurrence
  `f[i]=f[spf(i)]*f[i/spf(i)]` verifies complete multiplicativity; `f[1]=1`
  is required.
- `M` is the maximum absolute prefix sum and is computed in 64-bit integers.
- The reference is `R=7`, obtained from the completely multiplicative function
  with `f(2)=f(3)=-1` and `f(p)=1` iff `p mod 3 = 1`.  Its maximum prefix sum
  at `n=10^6` is 7.  It is a strong feasible reference, not a proof of global
  optimality.

## 183 - Maximum Independent Set

- Exactly `N` values, each 0 or 1, are required.  Every input edge is checked;
  any edge with both endpoints selected rejects the output.
- References were produced by several randomized greedy orderings, min-degree
  greedy runs, and a `(1,2)` local-improvement pass.  The stored `R` is the best
  feasible set size found, so it is always achievable, though not necessarily
  the true maximum.

## 27 - Rectangle-Free Point Set

- Exactly `k` distinct in-range points are required.
- The checker groups points by the smaller of the two grid dimensions and uses
  dynamic bitsets.  For every pair of groups, an intersection of size at least
  two means that a forbidden axis-parallel rectangle exists.
- `U` and all score branches are computed with long double arithmetic exactly
  as stated.

## 205 - Sequence Transformation

- `Q <= 3n` is enforced.  Operations 5 and 6 are each limited to two uses.
  All positions and operation-specific patterns are checked before applying a
  rewrite.  The final string must equal `s2` exactly.
- Rewrites are implemented on an implicit treap augmented with subtree sums and
  minimum/maximum prefix sums.  Matching parentheses and all constant-number
  substring rearrangements therefore run in `O(log n)` amortized time, so a
  legal `Q=3n` output remains practical.
- For operations 1-4, `x` is interpreted as the index of the leftmost `'('` of
  the left-hand pattern, as specified.  For operation 5, insertion positions
  `0..len` are accepted.  For operation 6, the two characters at `x` must be
  exactly `()`.
- A valid `Q=0` solution gets 100 under the statement's zero-operation rule.

