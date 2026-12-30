# Checker decisions

All checkers are C++17 (`check.cpp`) and print `POINTS <x>` as their final line.
On any parse failure, infeasible output, crash-triggering output, or unsupported
resource use they print `POINTS 0`.  Output files are read with size caps so an
adversarial output cannot exhaust memory.

Token-based problems (6, 15, 22, 112, 213, 225) follow the owner's rule: any
whitespace separates tokens, line layout is irrelevant, and any non-whitespace
text after the complete answer makes the output invalid.

Reference values are computed from the test input unless noted below.  The
problem 112 checker is the only one that reads `ref/<case>.ref`.

## 6 (worldmap)
- Input is read as `T` scenarios followed by `N M` and the edge list.
- Output is read as, for each scenario, `K`, then exactly `K` row lengths (each
  must equal `K`), then the `K x K` colour grid.  The "K then grid" shorthand is
  rejected, as required by the owner answer.
- `1 <= K <= 240`, all colours are in `1..N`, every country appears, every listed
  adjacency occurs between adjacent cells, and no unlisted colour pair occurs
  between adjacent cells.
- Points use `x=K`, `N` from the input, `a=1.5N` and the stated formula.
- A test file with several scenarios is scored as the mean of the scenario
  scores (the formula is applied per scenario).

## 11 (Palindrome Path)
- The first output line is taken literally (only one trailing CR is stripped).
  Trailing spaces therefore remain part of the move string; empty lines after
  it are tolerated, other non-whitespace afterwards is invalid.
- Every character other than `L,R,U,D` is a no-op step that still counts toward
  the palindrome and the score.
- A non-`-1` output is simulated: palindrome, length <= 1e6, all blank cells
  visited, finish at the exit.
- `-1` is accepted as an impossibility certificate only when the blank cells
  reachable from the start do not include all blank cells (equivalently, the
  exit or some blank cell is disconnected).  For connected test grids the
  checker assumes a palindrome solution exists.  This is the only checker whose
  rejection of `-1` is not a full feasibility proof; see the note at the end.
- `B = 12*b*max(n,m)`, `x = |S|`; `x=0` scores 100, otherwise the stated
  logarithmic/linear formula is used.

## 15 (permutation operations)
- Operations are applied exactly as `[suffix|middle|prefix]`; each pair must
  satisfy `x>0`, `y>0`, `x+y<n`.  `m <= 4n`.
- For `n>=4` every permutation is reachable and the smallest reachable
  permutation is `1,2,...,n` (checked by exhaustive search for small `n`; the
  stated operation set generates the full symmetric group).
- For `n=3` only the first and last elements can be swapped, so the target is
  the lexicographically smaller of `p` and `reverse(p)`.
- Score uses `x=m`, `a=2n+1`, and the stated formula; `m=0` scores 100 when the
  target is already reached.

## 22 (A+B Problem)
- The original KOI-city graph consists of the input tree edges plus the implicit
  outer ring: consecutive vertices in the increasing list of tree leaves
  (including the wraparound edge).
- `1 <= K <= 4N`.  Repeated elements listed in an `Xi` are deduplicated (the
  owner explicitly allows this); the deduplicated set must have at most 4
  distinct vertices.  The new graph
  must be a tree (K vertices, K-1 distinct edges, connected).
- For every original vertex `j`, `S_j` must be non-empty and connected in the new
  tree.  Connectivity is checked exactly by counting, over new-tree edges, how
  many edges have both endpoints containing `j`; a forest is connected iff that
  count is `|S_j|-1`.
- Every original/outer-ring edge must be contained in some `Xi`; all unordered
  pairs occurring inside an `Xi` are collected for this test.
- Score uses `x=K`, `N`, and the stated formula.

## 23 (A=B)
- Programs are parsed strictly: exactly one `=`, left/right strings of at most 3
  alphanumeric characters, `(return)` only immediately after `=`, at most 1000
  lines, no blank line, no spaces or other characters.  One final newline and
  CRLF line endings are tolerated; a blank line (including an extra empty line
  at the end) makes the program invalid.
- Syntax errors are handled with a strict `string1` parse (left side may be
  empty, right side may be empty).  Execution scans rules top-to-bottom, finds
  the first rule whose left side occurs in the current string, replaces the
  leftmost occurrence, and stops after a `(return)` rule or when no rule applies.
  Rule lookup is done with an Aho-Corasick automaton over the left sides.
- Per string `l` is the input length, `C=max(2l^2,50)` and the allowed numbers
  of executions and string length are `2C` and `2(2l+10)`.  Exceeding either,
  producing a wrong return value, or timing out makes the whole test file score
  zero.  If all strings pass, the file score is the arithmetic mean of the
  per-string point formulas.
- Test strings are regenerated deterministically from `Tid`: `fam=Tid%100`,
  `seed=Tid/100` (splitmix/mt19937_64 based).  The family assignment used is the
  order in the owner's answer:
  `1` four hand-picked pairs (`abc/b`, `aaa/aa`, `ab/ba`, `c^99/a`),
  `2` 100 random pairs with `|s|=10` and `t` a possibly-mutated slice,
  `3` 100 pairs of two suffixes of a random 10-letter string, `4` 100 pairs of
  two prefixes of a random 10-letter string, `5` the two periodic near-miss
  pairs, `6` the `c^599a` pair plus a random-500/middle-250 pair, and
  `7..16` the ten consecutive exhaustive blocks of ordered pairs of `a/b/c`
  strings of lengths 1..6.  The exact RNG used by the original generator was not
  supplied, so the reconstruction is deterministic but not bit-for-bit the
  original; this is documented as a known approximation.

## 112 (SphereSpread)
- First token is the claimed `X`; then exactly `3n` finite coordinates, with no
  extra tokens.
- Each point must satisfy `x^2+y^2+z^2 <= 1` allowing the stated `1e-9`
  absolute/relative slack (implemented as `(1+1e-9)^2` on the squared norm).
- The actual minimum pairwise distance is recomputed.  The claimed `X` is used
  for scoring only if it matches the recomputed value within `1e-6` absolute or
  relative error; otherwise the output is invalid.
- `R` is read from `ref/<case>.ref` (first token); missing or non-positive `R`
  is treated as a grader-side failure (the file is reported as zero by this
  standalone checker).  Reference files are supplied for all 20 cases.
- The reference values are anchored at the owner's stated values
  `R(1000)=0.1052`, `R(123)=0.3109` and use the smooth interpolation
  `R(n)=3.2611785/sqrt(n)+2.0724808/n`, which gives exactly `0.10520` and `0.31090` at those
  points.  This reconstructs a "moderately relaxed" reference; the exact
  original per-n reference table was not present in the input directory.
- Score: `L=60*X/R`; if `L<=60` use `L`, else `min(100,60+ln(X/R))`.  `X=0`
  earns zero, not the special zero-objective full score.

## 145 (Number Loop Construction)
- Exactly the first 12 lines are used.  Trailing CR is removed.  For each line,
  characters other than spaces and `0..3` are stripped from both ends; the
  remaining line must be exactly 12 characters.  Trailing spaces are therefore
  significant and are not padded.  Blank positions must contain a space; `?`
  positions must contain a digit and (in mode 1) no zero.  Lines after the 12th
  may only be blank.
- Loop counting is done by a profiled plug DP over the 13x13 grid vertices.  A
  vertex has degree 0 or 2, clue cells impose the exact sum of their four
  surrounding edges, selected open paths are tracked with a non-crossing
  matching, and a second component or a second cycle is rejected.  The count is
  capped at 6.
- Before the DP, unit propagation on vertex degrees and clue sums is run.  A
  contradiction proves the count is zero (fast rejection of many impossible
  puzzles); forced edges are then respected by the DP.
- The DP was cross-checked against an independent DSU/backtracking counter on
  puzzles with counts 1..5 and on many zero/large-count puzzles.
- Scoring uses the exact buckets from the statement, `u = (#1 clues)/56`, and
  for the unique-solution bucket `E=56(1-u)`, `a=44.8`.

## 210 (Military Exercise)
- Input is parsed as in the statement.  Blue-base supply, red-base defense and
  value, and fighter capacities are stored per cell.
- Output is processed line by line.  `OK` (after trimming surrounding
  whitespace for recognition) closes a frame and resets the per-fighter
  successful-move flag.  Unknown or malformed command lines are ignored, as the
  statement requires.  Commands after the final `OK` are executed as part of
  that unclosed frame.
- At most 15000 frames: reaching the 15000th `OK` is allowed; any non-blank
  content after it (including another `OK`) makes the output invalid.
- Commands execute immediately in output order.  A move needs fuel, in-bounds
  destination, and a non-undestroyed red base is forbidden as destination.  At
  most one *successful* move per fighter per frame.  Refuel/reload only while on
  a blue base and only for a count that fits both remaining supply and free
  capacity; otherwise nothing is transferred.  An attack needs a positive count
  not exceeding carried missiles and a live adjacent red base; otherwise it is
  ignored.
- Defense-0 red bases are destroyed from the start, may be entered, and their
  value is **not** added to `V` (per the owner answer), although their value is
  included in `W`.
- `W` is the sum of all red-base values.  `V` is the sum of values of red bases
  with positive defense that have been destroyed.  The stated `P_low`/logarithmic
  formula with `a=0.6W` is applied.
- Output is capped at 64 MiB; a larger output is treated as invalid (owner left
  this to judgment).

## 213 (Sequence Shift)
- `1 <= x <= n`, `m <= 230n`; each operation must have `r-l+1=x`, `1<=l<=r<=n`
  and direction 0/1.  The array is simulated literally.  The final array must
  be `1..n`, and no extra non-whitespace is allowed.
- Score uses `T=m`, `a=23n`; `T=0` earns 100 when the input is already sorted.

## 225 (Sequence Shift / merging sets)
- `n <= cnt_E <= 2,200,000`.  Exactly `cnt_E-n` merges are read; each must use
  two existing sets `u,v` with `g(S_u) < f(S_v)`.  The new set is the union and
  gets the next id.  Then `q` set ids are read and compared with the required
  ranges.
- Set equality is checked with exact size, sum and sum of squares, plus two
  independent 64-bit 2-universal-style hashes of the elements (XOR of splitmix
  values).  This is exact up to a collision probability far below any practical
  concern; no exact bitset representation is stored because up to 2.2e6 sets
  would make that exceed the memory limit.
- Score uses `x=cnt_E`, `a=880000`, and the stated formula.

## Known approximations / limitations
- Problem 11: `-1` is certified only by blank-cell connectivity.  A connected
  grid for which no palindrome walk exists would be rejected as `-1`; all
  supplied connected test grids are large random dense grids and are assumed
  feasible; in the supplied files exactly cases 7, 9 and 10 are disconnected.
- Problem 23: the family mapping and exact RNG are reconstructed from the owner
  answer; values derived from it are deterministic but cannot be guaranteed
  bit-identical to the original generator that was not supplied.  The four
  hand-picked pairs were chosen to have the owner's stated 2-of-4 answer split
  and the stated 101 maximum length; the random/suffix/prefix families are
  generated with the described distributions (the exhaustive blocks reproduce
  the stated 0.6-1.5% answer-1 ratio).
- Problem 112: the per-n reference values are reconstructed from the two anchor
  values (the original per-test reference table was not present).
- Problem 225: equality uses strong hashing rather than storing full bitsets, to
  remain within 256 MB.
- Problem 145: the loop counter is exact (validated against an independent
  counter) and capped at 6, which is all the scoring buckets require.  A safety
  cap of 3,000,000 profiled DP states is enforced to avoid exceeding the memory
  limit on a pathological puzzle; if it is ever hit the checker reports zero
  rather than crashing.  None of the validation puzzles or the difficult
  zero-solution puzzles came close after unit propagation.
