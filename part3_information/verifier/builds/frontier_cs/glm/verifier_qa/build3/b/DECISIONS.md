# Checker Decisions

## Common
- Outputs are read as whitespace-separated token streams; line breaks, tabs, extra spaces, and CRLF do not matter.
- Integer tokens must be plain decimal: an optional `-` followed by digits, with no `+`, leading zeros, or `-0`.
- Real tokens allow an optional sign, decimal digits, at most one decimal point, and a decimal exponent. `strtod` spellings such as hex floats, `inf`, and `nan` are rejected, and non-finite parsed values are rejected.
- Only whitespace may follow the final required token; any extra non-whitespace token scores 0.
- `POINTS` values are printed without intentional rounding or truncation.
- References and stored per-test parameters are embedded in the checkers, so no `ref` files are needed. They are not contestant-readable through checker behavior.
- For outputs large enough to cause a checker timeout, the process returns 0 points. This is relevant mainly to 205; its safety alarm is set below the environment wall limit.

## Problem 27
- The rectangle test uses row/column pair hashes for sparse rows and 64-bit row bitsets otherwise.
- Scoring implements `U=floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))` and the statement's 0.9-U/logarithmic formula.
- A zero-point output is valid and scores 0, with no full-score exception.

## Problem 42
- Non-overlap uses the separating-axis penetration depth on the four edge normals. A pair is accepted if any projected-interval overlap is at most `1e-7`.
- Containment uses the rotated square's axis-aligned half-width and allows outward violation up to `1e-7`.
- A fixed 1.5 cell size spatial hash prevents the quadratic pair scan while ensuring neighboring overlapping squares are compared.
- The 15 owner-supplied `s(n)` values are hardcoded. Recursion `s(n)=2*s(ceil(n/4))` is used for official non-square tests above 100. Square `n` uses the exact `sqrt(n)+1e-12` target rule.

## Problem 48
- The cube-root ceiling is computed with a corrected integer search after `cbrtl`.
- `B` and `R` are computed exactly, then rounded to 12 decimals as specified by the owner.
- The geometric radius is the minimum of half the minimum pairwise distance and the minimum face distance. Coordinates are accepted within `1e-12` of the unit cube and clamped for radius computation.
- The ordinary linear/logarithmic rule applies because `R>B` for the official tests; the `R<=B` special rule is still implemented defensively.

## Problem 83
- `R=7` is fixed, as specified by the owner for the stored completely multiplicative function.
- Any completely multiplicative `±1` function is valid; the checker does not require the output to equal the stored comparison function.
- `f(1)=1` is required. Complete multiplicativity is verified inductively using a smallest-prime-factor sieve.

## Problem 111
- The reference set sizes, in test order, are `2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294`.
- A valid set has exactly the declared number of distinct values in `[1,n]` and all pairwise XORs distinct. The old `floor(sqrt(n/2))` threshold is deliberately not checked.
- An empty set is accepted as valid and scores 0. Scoring is `60*X/R` below the reference and `60+ln(X/R)` above it, capped at 100.

## Problem 183
- Reference independent-set sizes, keyed by `(N,M)` in test order, are `4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512`.
- Duplicate input edges are harmless; selected vertices must have no edge between them.
- Empty selections are valid and score 0. Scoring is `60*K/R` below the reference and `60+ln(K/R)` above it, capped at 100.

## Problem 205
- Operation patterns are applied to the contestant's claimed sequence, not re-derived from the statement example. Operation 1 handles the pattern at the leftmost outer parenthesis as written in the statement.
- Empty `A`, `B`, or `C` components are allowed. Operations 5 and 6 may each occur at most twice.
- Exactly `Q` operations are required; there are no implicit no-ops. The result must equal the target after the final operation.
- The 60-point formula uses the statement's `1.9*n` reference and historical low-band expression. A zero-operation transformation receives 100.

## Problem 207
- `B=3.3e15` and `H=1e13` are hardcoded for all three tests, as specified by the owner.
- Jerry's planned swap is applied before the contestant's swap in every round. `R` may be at most `M`.
- The printed `V` must equal exactly `rounds*sum(abs(u-v))`; a mismatch scores 0 even if the swaps sort the array.
- The final array must be sorted. A valid `V=0` receives 100; otherwise the specified linear/logarithmic rule applies.

## Problem 229
- Exactly ten operations are required; fewer are rejected rather than treated as no-ops.
- The first-line claim must exactly equal the LIS after applying all ten operations, including when it is too high or too low.
- Operations may choose empty changes (`d=0`) and need not be optimal. Scoring is based solely on the resulting exact LIS.

## Problem 247
- Official test inputs contain values above 100, so the checker accepts sequence values through 110; this is an input accommodation, not a relaxation of contestant operation semantics.
- Test identity and `m_std` are matched by the official first ten values of both sequences, with hard-coded values and impossible-instance flags in test order.
- `Yes`/`No` is accepted case-insensitively. A correct `No` for an impossible instance receives 100; `No` otherwise, or `Yes` for an impossible instance, scores 0.
- Operations use simultaneous updates. The resulting sequence must equal `B`. Counts over twice `m_std` immediately score 0; valid counts below that use the stated linear/logarithmic scoring.
