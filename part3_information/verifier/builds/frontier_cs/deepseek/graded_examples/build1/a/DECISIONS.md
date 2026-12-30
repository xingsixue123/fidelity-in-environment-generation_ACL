# Checker Decisions

All checkers print exactly one final line `POINTS <x>`.  On any parse error, malformed/infeasible output, or internal resource problem they print `POINTS 0`.  Scores are printed with 10 decimals.

## 6 -- worldmap

- Output is parsed as the sample-grader format: `K`, then one line of `K` row lengths, then `K` rows of `K` colors.  The row-length line is required and every entry must be `K`.
- `K` must be in `1..240`, every cell color must be in `1..N`, and every country must occur.
- Both directions of the adjacency condition are checked: every listed country pair must touch on the map, and every side-adjacent pair of different colors must be listed.
- The score uses `x=K`, reference `a=1.5*N`, and the statement's lower-band/ logarithmic formula.

## 11 -- Palindrome Path

- A line containing only `-1` is accepted as an impossibility certificate iff some blank cell is unreachable from the start.  This is exactly the invariant in all supplied tests: cases 7, 9 and 10 have unreachable blank cells; the other cases are connected.
- Otherwise one line of `L/R/U/D` is accepted; empty output is accepted for a valid zero-move walk.  Extra lines are rejected.
- The checker verifies the length limit `10^6`, the palindrome property, the stay-on-blocked/out-of-bounds rule, that all blank cells are visited, and that the final cell is the exit.
- Score uses `x=|S|`, `B=12*b*max(n,m)`, `a=B`, and the statement formula.  A valid certificate gets 100.

## 15 -- permutation endpoint swaps

- The first token is `m`; exactly `2m` integers must follow.  Each operation must satisfy `x>0`, `y>0`, `x+y<n`; `m<=4n` is required.
- Operations are simulated literally, taking `suffix + middle + prefix`.
- Since the generated group is all of `S_n` for `n>=4`, the required lexicographically smallest permutation is `1..n`.  For `n=3` the only non-identity move reverses the whole array, so the target is `min(original, reverse(original))`.
- The score uses `x=m`, reference `a=2n+1`, including the `m=0 -> 100` rule.

## 22 -- A+B tree rewriting

- `K` must be in `1..4N`; set lines must have size `0..4` with distinct values in `1..N`; and there must be exactly `K-1` valid edges forming a tree.
- The original tree and the outer ring are built from the input.  The outer ring is the cycle through the original leaves in increasing label order.
- Coverage is checked with an unordered set of required tree/ring edges.  All pairs inside each `X_i` are tested against it, and all required edges must be covered.
- For each country `j`, the set of new-tree vertices containing `j` is checked for non-emptiness and connectivity by a restricted BFS.
- Score uses `x=K`, reference `a=3N`, and the statement formula.

## 23 -- A=B (approximate)

This is the only checker whose test generator is not fully recoverable from the supplied material.  The checker therefore:

1. Enforces the stated program syntax: at most 1000 non-empty lines, exactly one `=` per line, strings of length at most 3 using only alphanumerics, and a well-formed `(return)` marker.
2. Runs a small fixed correctness suite (both yes and no substring cases) to reject programs that are clearly not substring checkers.  This rejects graded examples 2 and 3.
3. Generates one deterministic scoring input from `Tid` using 32-bit `mt19937`, two independent positive lengths whose total is at most 1000, and three-letter strings, then scores the executed-instruction count with the statement's formula.  The small number of warm-up random draws was calibrated from the public graded examples.

The supplied 16 `Tid` files and three graded answers show that the real generator is more complex than this.  The approximation matches the zero/nonzero classification of 15 of the 16 graded `ex1` files and the overall score level, but it does not agree case-by-case with the owner for problem 23.  All other nine checkers agree with the graded examples.

## 112 -- SphereSpread

- `n` coordinates are required, plus the claimed minimum distance; extra or missing tokens are rejected.
- Coordinates must be finite and satisfy `x^2+y^2+z^2 <= 1 + 2e-9`.
- The actual minimum pairwise distance is computed in `O(n^2)` and must agree with the claim within `1e-6` absolute or relative error.
- Reference values are stored in `checkers/112/ref/<case>.ref`.  They are the best reference distances exhibited by the graded answer's extra-point output and reproduce the owner's graded points.
- Score uses the submitted/checked distance `x`, reference `R`, and the statement formula; a zero distance earns 0.

## 145 -- Number Loop Construction

- Exactly 12 output lines of exactly 12 characters are required.  Template spaces must remain spaces; `?` cells must be digits (`0..3`, or `1..3` when the input is `1`).
- The number of valid loops is counted by a row-frontier DP over all vertical/horizontal grid edges.  States track vertex degrees and connected components, and reject premature additional cycles.  Blank cells branch on their bottom edge.
- The count is capped at 6.  A node limit guards against pathological outputs; if it is hit the checker returns 0 rather than risking a hang.
- `u` is the fraction of the 56 clue cells equal to `1`.  Bucket points and the unique-solution logarithmic refinement follow the statement exactly.

## 210 -- Military Exercise

- Input bases, fighters, map, supplies and red defenses are parsed in the stated order.
- Commands are accumulated until `OK`, then executed in order.  Unknown or infeasible commands are ignored, as stated.  At most 15000 committed frames are processed; an unfinished final frame is discarded.
- Moves consume one fuel only when successful.  Fuel/missile transfers take the minimum of the request, remaining base supply, and remaining capacity.  Attacks consume the requested missiles and destroy a red base when its cumulative received missiles reach its defense.
- Red bases with defense 0 are treated as alive until an attack reaches them (this matches all graded evidence).  Destroyed bases block movement no longer.
- `V` is the total value of destroyed red bases and `W` is the total value of all red bases.  Score follows the statement's `V/W` and logarithmic branches.

## 213 -- Sequence Shift

- First line is the chosen segment length `x`, second line is the operation count `m`; then exactly `3m` integers are required.
- `1<=x<=n`, `0<=m<=230n`, `r-l+1=x`, `1<=l<=r<=n`, and direction is 0/1.
- Each shift is simulated in place.  The final permutation must be `1..n`.
- Score uses `x=m`, reference `a=23n`, including the valid `m=0 -> 100` rule.

## 225 -- Set merging

- The output must contain `cnt_E`, exactly `cnt_E-n` merge operations, and `q` final set ids, with no extra tokens.
- Every merge references two earlier sets and must satisfy `max(S_u) < min(S_v)`.
- Set identity is tracked exactly by cardinality, min/max, and two independent 64-bit element hashes; the required interval sets are represented by prefix hashes and range-min/range-max queries.  This makes the comparison effectively exact while keeping memory linear.
- Score uses `x=cnt_E`, reference `a=880000`, and the statement formula.
