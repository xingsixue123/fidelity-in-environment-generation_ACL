# Checker decisions

All checkers print only the final `POINTS <x>` line (plus nothing else on stdout).
They use the formulas from the corresponding statement, clamp the result to
`[0,100]`, and print 10 decimal places.  Outputs are read with bounded file
sizes so a malformed or enormous output cannot make a checker allocate without
limit.

## 6 - worldmap

- Output is parsed with the sample-grader format: for each input scenario,
  `P`, then `P` row lengths, then the `P x P` colors.  The row-length line is
  token-based, so the blank separator line is optional.  All row lengths must
  equal `P`, `1 <= P <= 240`; trailing extra tokens are rejected.
- A map is valid iff every color occurs, every pair of adjacent different
  colors is an input edge, and every input edge occurs somewhere on the map.
  Same-colored adjacent cells are always allowed.
- Score uses `x = P` exactly as in the statement.

## 11 - Palindrome Path

- The output is one line: either `-1`, or a palindrome over `LRUD`.  An empty
  file is treated as the empty palindrome.  Extra non-empty lines are invalid.
  The walk is simulated with the statement's "failed move stays" rule; final
  position, visited cells, and palindrome property are checked exactly.
- `-1` is accepted as an impossibility certificate exactly when the start
  component does not contain all blank cells or does not contain the exit.
  This is the standard necessary condition and is the criterion used here.
  It does not independently prove impossibility for every connected maze; if
  a connected instance had no palindrome solution, `-1` would be rejected.
- Score uses `B = 12 * blank_count * max(n,m)` and `x = |S|`.

## 15 - permutation operations

- `m` must satisfy `0 <= m <= 4n`; every operation must satisfy
  `x>0, y>0, x+y<n`.  Operations are applied literally as `[A|B|C] -> [C|B|A]`.
- For `n >= 4` the operation set generates the whole symmetric group, and the
  lexicographically smallest reachable permutation is the identity.  For
  `n = 3` the only operation is `(1,1)`, so the target is
  `min(p, reverse(p))` lexicographically.
- Score uses `x = m`.  `m=0` earns 100 only after the target check succeeds.

## 22 - A+B Problem (tree decomposition)

- The complete output is parsed: `K`, `K` bags, and `K-1` edges.  We require
  `1 <= K <= 4N`, `|Xi| <= 4`, distinct bag elements in `[1,N]`, valid new-tree
  edges, and that the new graph is a tree (no cycle, connected).
- Original tree edges and all outer-ring edges (consecutive leaves in increasing
  order, including the cyclic last-to-first edge) must be contained in at least
  one bag.
- For each country `j`, let `occ[j]` be its number of bag occurrences and
  `inside[j]` the number of new-tree edges whose two endpoint bags both contain
  `j`.  In a tree, `Sj` is connected iff `occ[j] > 0` and
  `inside[j] == occ[j]-1`; this is checked exactly.
- Score uses `x = K`.

## 23 - A=B

- Program parsing is strict: at most 1000 non-trailing-blank lines, exactly one
  `=` per line, only alphanumeric characters in `string1`/`string2`, lengths at
  most 3, and `(return)` only as the immediate start of the right-hand side.
  Empty `string1`/`string2` are allowed.
- Execution follows the statement: first matching instruction, replace the
  leftmost occurrence (empty pattern inserts at position 0), return instructions
  replace the whole string and stop.  The execution and string-length limits are
  enforced exactly.  A time guard prevents an adversarial non-terminating
  program from hanging the checker.
- `Tid` seeds a deterministic SplitMix64 generator producing five subcases with
  total input lengths equal to 3..10, 30..80, 150..250, 450..550 and 900..1000.
  Strings use only `a,b,c`; cases alternate between forced-substring and
  no-substring constructions, with a fallback that rechecks the actual
  substring relation.
- Each subcase is scored separately with `l = |s|+1+|t|`, `C=max(2*l*l,50)`,
  and `x =` executed instructions; incorrect or limit-exceeding subcases receive
  0.  The file score is the arithmetic mean of the five subcase scores.

## 112 - SphereSpread

- Coordinates must be finite and have squared norm at most `1 + 2e-9` (slightly
  looser than the stated `1e-9` norm tolerance to allow normal floating-point
  roundoff).  The claimed minimum distance must match the computed minimum over
  all pairs within absolute or relative error `1e-6`.
- `R` is read from `ref/<case>.ref`.  The references were generated offline with
  a Riesz-energy repulsion solver (`p=4`, 3000 iterations, Fibonacci-lattice
  start) for each test `n`; the stored value is the achieved minimum distance.
- Score uses `X = claimed minimum distance`.  `X=0` receives 0 (there is no
  zero-objective perfect award for a maximizing objective).

## 145 - Number Loop Construction

- Output must be exactly 12 lines of exactly 12 characters.  Spaces must match
  the template exactly (trailing spaces are required); a `?` cell must be a
  digit allowed by the input task, and there must be 56 clue cells.  A 1 is
  counted for `u`.
- Valid loop solutions are counted exactly, capped at 6.  The checker uses an
  exact propagating DFS with a node limit to find up to 6 solutions quickly; if
  the limit is hit, it falls back to a connectivity/profile DP that counts
  single-loop 2-factors with clue constraints.  Cycles are recognized through
  DSU connectivity, and solutions with more than one loop are rejected.
- Scoring is the statement's bucket formula with `c` capped at six and
  `u = ones/56`; the unique-solution bucket uses `E=56*(1-u)`, `a=44.8`.

## 210 - Military Exercise

- Input bases are parsed in the stated order (blue bases first, then red), using
  a token scanner so line breaks in the input are irrelevant.
- Output is a sequence of frames separated by `OK`.  A final group of commands
  without a terminating `OK` is treated as one last frame.  Missing frames are
  treated as idle.  Unknown or malformed command lines are ignored as required.
- Per fighter per frame at most one `move` command is attempted.  A move is
  successful only if the target is inside the grid, is not an undestroyed red
  base, and the fighter has fuel; otherwise it is ignored (fighter stays).
  Refuel/reload transfers as much as possible up to command count, base supply,
  and capacity.  Attacks require enough missiles, an adjacent undestroyed red
  base, and reduce its remaining defense by exactly the command count.
- Score uses `W = sum of all red values`, `V = sum of values of destroyed red
  bases`, and the statement's `P_low`/logarithmic branch with `a=0.6*W`.

## 213 - Sequence Shift

- Output must contain `x`, `m`, and `m` triples.  We require `1 <= x <= n`,
  `0 <= m <= 230n`, `l <= r`, `r-l+1=x`, and `d in {0,1}`.  Operations are
  applied by one-step cyclic rotation (left for `d=0`, right for `d=1`), and the
  final permutation must be exactly `1..n`.
- Score uses `T=m`; the valid `T=0` case receives 100.

## 225 - set merging

- We parse `cnt_E`, exactly `cnt_E-n` merges, and `q` final set IDs.  We require
  `n <= cnt_E <= 2,200,000` and all IDs in range.  For each merge `(u,v)` we
  enforce `max(S_u) < min(S_v)` using stored value minima/maxima.
- Required sets are compared exactly with the value set of the corresponding
  index interval.  Values are represented as `<=4096`-bit bitsets; a set is
  expanded through its immutable merge tree.  The merge condition makes these
  trees disjoint, so expansion is bounded by the number of original elements.
- Score uses `x = cnt_E` and the statement's lower band/log branch with
  `a=880000`.

## Known approximations / limitations

- Problem 11 describes an impossibility certificate but gives no certificate
  payload.  This checker accepts `-1` when the standard connectivity obstruction
  holds; it does not have a general independent palindrome-existence prover.
- The 145 checker's fast DFS has a node budget; extremely hard instances that
  exceed it fall back to the DP, which is exact but can be slower.  The available
  tests and the tested sample puzzles complete quickly.
