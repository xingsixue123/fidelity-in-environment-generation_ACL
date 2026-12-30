# Checker decisions

General conventions: all checkers print exactly one final `POINTS <x>` line with
`x` in `[0,100]`.  Non-finite or out-of-range scores are clamped.  Except where
noted below, the output is parsed strictly: required tokens must exist, be in
range, and no non-whitespace token may remain after the specified output.  A
malformed or infeasible output gets 0.  Scores use the logarithmic/lower-band
rules exactly as written in each statement.

## 11 - Palindrome Path

- A non-`-1` output must be one line of at most `10^6` characters from `LRUD`.
  The line must be a palindrome; it is simulated with blocked/out-of-bounds
  moves treated as stays.  The final cell must be the exit and every blank cell
  must have been visited.  An empty file is accepted as the empty move string.
- An impossibility certificate `-1` is accepted only when some blank cell
  (including the exit if applicable) is in a different 4-neighbour component
  from the start.  For the supplied tests this separates all feasible cases from
  the intentionally disconnected ones.  A connected instance is not declared
  impossible by this checker; such a certificate gets 0.
- Score uses `B = 12*b*max(n,m)`, with `b` the number of `1` cells.

## 112 - SphereSpread

- The first token is the claimed minimum distance.  Exactly `n` triples follow
  (trailing extra tokens are ignored).  Coordinates must be finite and satisfy
  `sqrt(x^2+y^2+z^2) <= 1 + 1e-9`.
- The actual minimum pairwise distance is recomputed in `long double`.  The
  claim is accepted iff `|claim-actual| <= 1e-6 + 1e-6*actual`.
- The reference files `ref/<case>.ref` contain a feasible lower bound obtained
  offline by high-exponent Riesz-energy optimization from Fibonacci starts.  The
  stored number is the minimum distance of the generated point set, so it is a
  realizable value, not an unattainable upper bound.  Values may be slightly
  below the true optimum for very large `n`.

## 145 - Number Loop Construction

- The 12 physical lines must match the fixed template exactly, including
  trailing spaces.  `?` cells must be digits; in input mode 1 digit `0` is
  rejected.  Extra blank lines after the grid are allowed.
- The checker enumerates all loop edge sets using vertex-by-vertex DFS with
  degree constraints, incremental clue counts, rollback DSU connectivity and
  early rejection of multi-cycle partial graphs.  At most six solutions are
  needed, so enumeration stops at six.  A completed cycle is accepted only when
  it is the unique selected component and all clue counts are exact.
- The score buckets, capped solution count, and unique-solution deficit formula
  follow the statement verbatim.
- The enumerator has an internal 8.5-second guard.  If an adversarial puzzle
  makes exact enumeration exceed it, the checker treats the solution count as
  `>=6` rather than hanging.  This fallback was not reached by the supplied
  tests or by all-0/all-1/all-2/all-3 stress puzzles.

## 15 - Lexicographically Smallest Permutation

- Operations are simulated exactly as `[Prefix|Middle|Suffix] ->
  [Suffix|Middle|Prefix]`, requiring `x>0`, `y>0`, `x+y<n`, and `m<=4n`.
- For `n>=4` every permutation is reachable, so the required target is
  `1,2,...,n`.  For `n=3` the only legal operation is full reversal, so the
  target is the lexicographically smaller of the input and its reversal.  This
  distinction matters only for the smallest allowed `n`.
- Score uses the submitted operation count `m`; no separate check that the
  contestant used the minimum possible count is made, because the statement
  scores exactly `m` among correct outputs.

## 210 - Fighter Scheduling and Base Strikes

- Input is parsed with a token reader, which tolerates CRLF and extra spaces.
- Commands are grouped into frames by lines containing exactly `OK`.  A final
  incomplete frame (no terminating `OK`) is ignored, as is output after 15000
  frames.  Malformed, unknown and infeasible command lines are ignored.
- A fighter may make at most one move command per frame.  Fuel is consumed only
  on a successful move.  Moving into an undestroyed red base is illegal;
  destroyed red cells are traversable.
- Refuel/reload commands transfer the minimum of the requested amount, remaining
  base supply, and free capacity.  Negative amounts are ignored.  Multiple
  transfers in one frame are allowed.
- Attacks must have a live adjacent red target, enough carried missiles, and a
  nonnegative count.  Cumulative damage destroys a base when it reaches its
  defense.  A red base with `d=0` is considered destroyed from the start (its
  value is included in the initial reward), matching the literal cumulative rule.
- `W` is the sum of all red-base values; `V` is the sum of destroyed values.
  Command/frame and line-count safety caps prevent adversarial output from
  exhausting time or memory.

## 213 - Sequence Shift

- The chosen `x` must be in `[1,n]`; every operation must have `r-l+1=x`,
  `1<=l<=r<=n`, direction 0/1, and `m<=230n`.  Operations are simulated on the
  permutation and the final permutation must be sorted.
- Score is based on the submitted operation count `T=m`; `T=0` gets the stated
  100-point exception only when the input was already sorted.

## 22 - A+B Problem (tree construction)

- The input contains only `N` and the `N-1` parent values, so the outer ring is
  reconstructed from the original tree's leaves, sorted increasingly and joined
  cyclically.
- `K` must be in `[1,4N]`.  Each line supplies `|X_i|` (at most 4) and distinct
  country labels.  The following `K-1` edges must form a tree (endpoints valid,
  no self-loop, no cycle, connected).
- Every required original-tree or outer-ring edge must occur in some `X_i`.
  For each country, the set of new vertices containing it must be nonempty and
  connected; in a tree this is checked exactly by
  `internal_edges = |S_j|-1`.
- Score is based on `K` using the statement's formula.

## 225 - Set Merging

- The output's `cnt_E` must satisfy `n<=cnt_E<=2,200,000`, and every merge must
  reference existing sets and satisfy `max(S_u)<min(S_v)`; new IDs are assigned
  in increasing order.
- Every one of the `q` required intervals is checked for exact set equality.
  Exact min, max, size and sum of values are checked, together with two
  independent 64-bit XOR fingerprints of the values (one fingerprint per value,
  generated from the input seed).  This is a probabilistic exact-set check with
  negligible collision probability, used to keep memory bounded for up to
  2.2 million constructed sets.
- Score uses the submitted `cnt_E`.

## 23 - A=B

- Program lines must contain exactly one `=`, left/right strings of length at
  most 3 using alphanumerics only, and the optional exact `(return)` marker on
  the right.  Blank lines are ignored; more than 1000 nonblank instructions is
  invalid.
- The interpreter uses the statement's leftmost-replacement rule, replaces the
  whole current string for `(return)`, and enforces the per-test execution and
  string-length limits.  Aho-Corasick matching finds the first executable
  instruction efficiently.  Wrong output or exceeding a hard limit on any
  subcase makes the whole program invalid.
- The statement does not define the official `Tid`-to-test generator.  The
  checker therefore uses a deterministic generator seeded by `Tid`, producing
  16 subcases with lengths from 3 to 1000, including forced substring hits,
  forced misses and repetitive strings.  Per-subcase `E` scores are averaged as
  required.  Correctness is tested on this representative set; it is not an
  exhaustive test of all possible `sSt` strings.

## 6 - World Map

- The input is the sample-grader format: `T` followed by the scenarios.  The
  output must contain one map block per scenario: `K`, the `K` row lengths (all
  equal to `K`), then the `K` rows of `K` colour numbers.  The blank line shown
  in the statement is optional whitespace.
- `1<=K<=240`, colours are in `[1,N]`, and every colour must appear.  Every
  side-adjacent pair of different colours must be an input adjacency, and every
  input adjacency must occur at least once on the map.
- Score is the arithmetic mean over scenarios in the file, using the `K`
  formula from the statement.
