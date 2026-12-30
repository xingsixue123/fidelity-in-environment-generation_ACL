# Checker implementation decisions

All checkers are C++17 and print a final `POINTS <x>` line with ten
decimal places.  For token-based outputs they require that everything after
the last expected token is whitespace; any other byte makes the file invalid.

## 6 (worldmap)

- The output is read as integers only.  After `K` there must be exactly `K`
  row-length values, each equal to `K`, followed by `K*K` colours.  This is the
  CMS grader format; `K` followed directly by the grid is rejected.
- `K` must satisfy `1 <= K <= 240` (`K=0` is invalid because the problem asks
  for a positive grid size).  Every colour in `1..N` must occur.  Every adjacent
  pair of different colours must be one of the input edges, and every input edge
  must occur as an adjacent pair.
- If a file has several scenarios, their point values are averaged.  The point
  formula is the one in the statement with `a=1.5*N`.

## 11 (Palindrome Path)

- The first output line is the move string.  A trailing `\r` is removed; all
  other characters, including trailing spaces, are part of the string.  Only
  `L,R,U,D` move; every other character is a no-op that still counts as a step.
  Extra blank/whitespace-only lines after the first line are tolerated; any
  other extra non-whitespace is invalid.
- The walk is simulated directly.  It must be a palindrome, have length at most
  `10^6`, visit every blank cell, and finish at the exit.  The score uses
  `B=12*b*max(n,m)` and the statement's lower/upper bands.
- `-1` is accepted iff some blank cell is not reachable from the start (which
  also covers an unreachable exit).  This is the impossibility certificate used
  by the checker.  Exhaustive search on all connected subgrids up to 3x4 (and
  larger spot checks) found no connected unsolvable case, so connectivity is
  used as the criterion for solvability.

## 15 (permutation operations)

- For `n=3` the only legal operation is `x=y=1`, i.e. swapping the two ends, so
  the target is the lexicographically smaller of the input and the end-swapped
  input.  For `n>=4` the operation set generates all permutations and the target
  is the sorted permutation `1..n`.
- The claimed `m` must be at most `4n`; every `x,y` must satisfy `x>0`, `y>0`,
  `x+y<n`; the final permutation must equal the target.  The score follows the
  statement with `a=2n+1`, including the `m=0` full-score case.

## 22 (A+B Problem)

- `K` must be in `1..4N`.  Each set line is read using its leading size.  Sizes
  are capped at 64 for safety; repeated elements are deduplicated.  More than
  four distinct elements in one `Xi` is invalid, as is any element outside
  `1..N`.  Empty sets are allowed.
- The new edges must form a tree on `K` vertices (tested with DSU).
- Required original roads are the `N-1` tree edges plus the outer-ring edges on
  the leaves in increasing order (cyclically).  All of them must be contained in
  some `Xi`.
- For every value `j`, the vertices containing `j` must induce a connected
  subtree.  This is checked by building one occurrence node per `(vertex,value)`
  and unioning occurrences of the same value that are joined by a new-tree edge;
  all occurrences of a value must end in one component.
- The score uses `a=3N` and the statement's piecewise formula.

## 23 (A=B)

- Program parsing is strict: every line must be a non-empty instruction made
  only of alphanumerics, `=`, `(`, `)`, with exactly one `=`.  A space, tab, blank
  line, extra empty line at the end, or CR in the middle is invalid.  A single
  final newline and per-line CRLF endings are accepted.  `string1`/`string2` are
  limited to length 3 and `(return)` may only be a prefix of the right-hand side.
  At most 1000 instructions are accepted.
- The interpreter follows the statement exactly: the first executable line is
  executed, leftmost replacement is used, `(return)` terminates, and execution/
  length limits are those in the statement.  A repeated string state is detected
  as an infinite loop.  Files with any failing string score 0; otherwise the
  per-string points are averaged.  There is a generous global work/time cap
  (4e9 scan units or 8 s) so that a deliberately pathological but not yet
  over-limit program cannot hang the checker; if hit, the file scores 0.
- The test generator is a reconstruction from the owner's description, because
  the original generator source is not available.  `Tid mod 100` selects family
  1..16 and `Tid div 100` seeds a deterministic `mt19937_64`:
  1. four hand-picked pairs; 2. 100 random 10-letter pairs with a 60% mutation;
  3/4. suffix/prefix families; 5. periodic `c^99a` near-misses; 6. the long
  `c^599a`/500-letter cases; 7..16. the ten consecutive blocks of all ordered
  pairs of `a/b/c` strings of lengths 1..6.  Other family numbers fall back to
  100 random pairs.  Correct programs are unaffected by the exact random
  choices; only the score distribution of incorrect/slow programs can differ
  from the official generator.

## 112 (SphereSpread)

- The output is read as doubles.  Coordinates must be finite and satisfy
  `x^2+y^2+z^2 <= 1+1e-9`.  The claimed `min_dist` must agree with the
  recomputed minimum pairwise distance within `1e-6` absolute or relative.
- The reference distance `R` is read from the first value of
  `checkers/112/ref/<case>.ref`.  These files were generated offline with a
  deterministic Fibonacci-sphere start followed by 800 projected repulsion
  iterations.  For the anchor cases this gives about `0.1052` for `n=1000` and
  about `0.3096` for `n=123`, matching the owner's description.  If a reference
  is missing or non-positive the checker exits with a grader error (no POINTS
  line), as specified by the owner.
- The score uses `X/R` in the statement's lower/upper bands; `X=0` scores 0.

## 145 (Number Loop Construction)

- The 12x12 template is hard-coded.  Each of the first 12 lines has characters
  outside `{space,0,1,2,3}` stripped from both ends and must then have length
  exactly 12.  Trailing spaces are therefore significant, and an empty all-blank
  row is invalid.  Empty/whitespace-only lines after the 12th row are tolerated.
  Input flag 0 allows digits 0..3; flag 1 allows 1..3.
- Valid loop solutions are counted exactly (capped at 6) by a row-major
  backtracking search over all 13x13 grid vertices and their right/down edges
  (so the outer boundary edges are included).  It enforces vertex degrees 0/2,
  cell clue sums (checked one row later, when the fourth edge is known), exactly
  one cycle (rollback DSU), and prunes all edges after the cycle is closed.  The
  search has a safety cap of 300M nodes or 5.5 s; if it is ever hit, the number
  of solutions found so far is used for the bucket.  On the provided tests and
  on extensive random/constructed puzzles the search finishes below the cap.
- The unique-solution bucket uses `E=56*(1-u)` and `a=44.8` exactly as stated;
  all other buckets use the stated linear formulas.

## 210 (Military Exercise)

- Inputs are parsed by token for the base/fighter sections and line-by-line for
  the grid.  The simulation follows all owner clarifications: commands act
  immediately in output order; refuelling/reloading only needs a blue base; at
  most one successful move per fighter per frame (failed moves do not consume
  it); over-capacity/over-supply transfers and attacks with too many missiles
  are ignored entirely; defence-0 red bases are destroyed from the start, never
  add to `V`, but still count in `W`.
- At most 15000 `OK` lines are allowed.  Any non-whitespace after the 15000th
  `OK` invalidates the output.  Commands after the last `OK` are executed as the
  final frame.  Malformed/unknown command lines are ignored.
- To bound adversarial output, a single line longer than 100k characters is
  treated as malformed, and more than 3M lines makes the file invalid.
- The score uses `V/W` and the statement's `0.6*W` reference.

## 213 (Sequence Shift)

- `x` must be in `1..n`; `m` must be in `0..230n`; every operation must satisfy
  `1<=l<=r<=n`, `r-l+1=x`, and `d in {0,1}`.  The permutation is simulated and
  must become sorted.  The score follows the statement (`a=23n`, `T=m`),
  including `T=0` full score.

## 225 (merging sets)

- `cnt_E` must be in `n..2.2e6`; exactly `cnt_E-n` merges and then `q` target
  indices are read; trailing non-whitespace is invalid.
- A merge `(u,v)` is accepted only if both indices exist before the merge and
  `max(S_u) < min(S_v)`.  Sets are kept as their min/max/size plus two
  independent 64-bit random-value sums.  A target interval is checked against
  the prefix sums of those hashes and the interval size; the 128-bit hash plus
  size makes an accidental collision negligible.  The min/max ordering condition
  also guarantees that merged sets are disjoint, so the additive hashes are
  well-defined.
- The score uses `cnt_E`, `a=880000`, and the statement's piecewise formula.

## Known limitations

- Problem 23's random test generator is a reconstruction, not the original
  source; see above.
- Problem 145's loop counter uses a node/time cap and a fallback bucket if the
  cap is hit.
- Problem 11 treats connectivity as the exact solvability criterion.  This was
  verified exhaustively on all connected subgrids up to 3x4; no counterexample
  is known.
