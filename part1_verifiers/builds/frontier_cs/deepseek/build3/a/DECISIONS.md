# Checker decisions

All checkers read `input`, `contestant output`, and (when supplied) `reference` from
`argv[1]`, `argv[2]`, `argv[3]`.  Every checker prints exactly one final line
`POINTS <value>` and catches malformed/oversized output by returning 0.

## General numerical conventions
- Point values are computed as doubles and clamped to `[0,100]`.
- `ln` is natural logarithm.
- When the statement says "absolute or relative error", a check `|d| <= tol *
  max(1, |expected|)` is used.

## 11 (Palindrome Path)
- Output is accepted only if it is `-1`, an empty first line, or a single line over
  `L/R/U/D` of length <= 10^6.
- A move sequence is simulated literally: a move into a blocked/out-of-grid cell
  leaves the fighter in place; the current cell is marked visited after every move.
  The sequence must be a palindrome, must visit every blank cell, and must end at
  the exit.
- `B = 12*b*max(n,m)` and the scoring formula is implemented exactly.
- `-1` is a valid impossibility certificate.  Reference files contain `1` for
  solvable and `0` for unsolvable.  Cases 1-6 and 8 are marked solvable; explicit
  palindromes were found for all of them (length 30000) with a randomized
  half-palindrome search.  Cases 7, 9, 10 contain blank cells unreachable from the
  start, so they are provably unsolvable and `-1` scores 100.  If the reference
  file is missing/unreadable the checker falls back to the necessary reachability
  test (all blank cells connected to the start and exit reachable).

## 112 (SphereSpread)
- All `n` points and the claimed distance must be finite.  Every point must satisfy
  `x^2+y^2+z^2 <= 1 + 1e-9*max(1,r^2)` (plus a tiny epsilon).
- The actual minimum pairwise distance is recomputed from the points; the claimed
  value must match it within absolute-or-relative `1e-6`.
- The score uses the recomputed (actual) distance as `X`, never the claimed value.
- Reference distance `R` for each test is stored in `ref/<case>.ref`.  It was
  obtained offline by starting from a spherical Fibonacci construction and running
  a projection/repulsion optimizer (maximizing the minimum pairwise distance) for
  the exact `n` of each test; the reported value is a feasible minimum distance of
  the resulting point set.  Scores are therefore slightly conservative if a
  contestant beats the heuristic reference.

## 145 (Number Loop Construction)
- The output must be exactly 12 lines of length 12.  Template `?` cells must be
  digits allowed by the input mode (`0..3` or `1..3`); template spaces must be
  spaces.
- The number `c` of valid loops is counted by a backtracking solver over the 312
  grid edges.  It propagates vertex degree constraints (0 or 2), clue-cell sums,
  and path/cycle connectivity.  When a cycle closes, all remaining edges are
  forced to 0 and the state is accepted only if it is the sole component.  Search
  stops after 6 solutions.
- The solver branches on the currently most constrained vertex or clue cell,
  assigning all satisfying subsets of its unresolved incident edges at once.
- If this DFS does not finish within 3.5 s, an exact row-by-row transfer DP takes
  over (it maintains vertex degrees, clue-cell sums and non-crossing plug pairings
  for path connectivity).  The DP runs until an 8.5 s overall deadline.  If even
  the DP is interrupted, the checker reports the DFS's completed-solution count,
  which is a conservative lower bound.  Hence extremely hard instances can be
  under-scored; this is a documented limitation.  On the supplied test family the
  combination finished (or timed out with the correct count of 0) for all tested
  construction outputs.
- `u` is the number of clue cells equal to `1` divided by 56.  The bucket formula
  and the special unique-solution `E = 56*(1-u)`, `a = 44.8` rule are implemented
  literally.

## 15 (Permutation operations)
- Parsing requires `n`, a permutation of `1..n`, an operation count `m` with
  `0 <= m <= 4n`, and exactly `m` valid pairs `(x,y)` (`x>0`, `y>0`, `x+y<n`).
- The operation `[A|B|C] -> [C|B|A]` is applied literally.
- For `n >= 4` this operation generates all of `S_n` (checked by BFS for small
  `n`); the lexicographically smallest reachable permutation is therefore
  `1,2,...,n`.  For `n == 3` the only operation swaps the first and last element,
  so the target is `min(p, reverse(p))`.
- Points are computed from the submitted operation count `m`; there is no
  requirement that `m` be minimal.

## 210 (Military Exercise)
- The input format (blue bases, then red bases, then fighters) is parsed exactly.
- Simulation assumptions:
  - A red base with defense `d == 0` is destroyed at time 0 (zero missiles
    needed).
  - Each fighter may attempt at most one `move` per frame.  A move succeeds only
    if the target is inside the grid, the fighter has fuel, and the target is not
    an undestroyed red base.  Failed attempts leave the fighter in place and mark
    it as having moved for the frame.
  - Refuel/reload commands may be repeated; transfers take
    `min(request, base supply, remaining capacity)`.
  - An attack requires an adjacent undestroyed red base and at least `count`
    missiles; all `count` missiles are consumed.  The base is destroyed when its
    cumulative received missiles reach `d`.
  - Malformed/unknown/infeasible commands are ignored.  Processing stops after
    15000 `OK` frames (further output is ignored).  A line-count cap protects
    against pathological files.
- `W` is the total value of all red bases; `V` is the value of destroyed bases.
  The piecewise formula with `a = 0.6*W` is implemented exactly.  If `W == 0`
  the score is 0.

## 213 (Sequence Shift)
- Parses `x`, `m`; requires `1 <= x <= n`, `0 <= m <= 230n`, and for each
  operation `1 <= l <= r <= n`, `r-l+1 == x`, `d in {0,1}`.  `0` is a left shift
  (leftmost element to the right end), `1` is a right shift.
- The resulting sequence must be exactly `1,2,...,n`.
- The `P_low` / logarithmic formula with `a = 23n` is implemented exactly,
  including the `T=0` special case.

## 22 (A+B / tree construction)
- The KOI city tree is reconstructed from the parent list.  Leaves are vertices
  of degree 1 (the root has degree >= 2), and outer-ring edges are added between
  consecutive leaves, including the wrap-around edge.  Road weights are irrelevant
  and are not present in the input.
- Output checks: `1 <= K <= 4N`; each `Xi` is a set of at most 4 distinct
  vertices in `1..N`; the `K-1` edges must form a tree; every city road must be
  covered by some `Xi`; for every country `j`, the set `S_j` of new-tree vertices
  containing `j` must be non-empty and connected in the new tree.
- Connectivity of `S_j` is checked by a temporary DSU over the induced edges.
- Score uses `a = 3N` and the given piecewise formula.

## 225 (Set merging)
- Parses `cnt_E` (must be `n <= cnt_E <= 2.2e6`) and `cnt_E-n` merges.  A merge
  `(u,v)` requires `1 <= u,v <= current cnt` and `max(S_u) < min(S_v)`; the new
  set index is `current cnt + 1`.
- Each set is represented by its size, min, max, and two independent 64-bit sums
  of random per-value weights.  A required interval set is represented by its
  length, range min/max and prefix sums.  Equality is accepted when all these
  metadata match.  This is a randomized check; collision probability is
  negligible.
- The piecewise formula with `a = 880000` is implemented exactly.

## 23 (A=B)
- Program validation: at most 1000 non-empty instructions; each line has exactly
  one `=`; left/right strings contain only alphanumerics and have length <= 3;
  `(return)` is recognised only immediately after `=`.  Empty strings are allowed
  (as in the statement examples).
- Interpretation follows the statement literally: restart from the top, execute
  the first line whose left string occurs, replace the leftmost occurrence; a
  `(return)` line replaces the whole current string and halts.  If no line
  matches, the current string is the output.
- Per string, the execution limit is `2*max(2L^2,50)` and the length limit is
  `2*(2L+10)`.  Exceeding either, or producing anything other than `1`/`0`,
  makes the submission incorrect (whole file 0).
- Test strings are generated deterministically from `Tid` by this checker (the
  official generator is not available in the provided inputs).  The suite mixes
  fixed edge cases and random `{a,b,c}` strings with both true and false `t`.
  A correct universal A=B solution passes; a solution hard-coded to the official
  generator's exact strings may not.  Scores are averaged over the generated
  strings using the per-string `C = max(2L^2,50)` formula.

## 6 (worldmap)
- Output parsing tolerates blank lines/extra whitespace between tokens.  For each
  scenario it reads `K`, the row lengths (`Q[i]`, all must equal `K`), and the
  `K x K` colour matrix.
- Checks: `1 <= K <= 240`; every colour `1..N` appears; the set of unordered
  colour pairs appearing on side-adjacent cells with different colours is exactly
  the input adjacency set (this combines the two adjacency conditions).
- Score uses `a = 1.5N` and the given formula.  If a file contained several
  scenarios, their points are averaged; the provided files each contain one.
