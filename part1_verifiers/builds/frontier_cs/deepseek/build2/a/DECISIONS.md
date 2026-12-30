# Checker design decisions

All checkers print exactly one final line `POINTS <x>` with `x` clamped to
`[0,100]`.  Inputs are read as their original byte stream; contestant outputs are
treated as untrusted text and never allowed to crash the checker (Python
checkers catch every exception, C++ checkers bound every read/loop).  Each
checker implements the statement's scoring expression literally, including the
special-cases for a zero objective.

Common choices:

* Whitespace / token parsing is lenient (any whitespace splits tokens, extra
  trailing tokens are ignored) unless the statement makes a format exact.
* "Invalid or infeasible output" means: malformed tokens, a violated hard limit
  (operation/instruction/step/K limits), a wrong permutation/set/route, or a
  construction that fails any stated feasibility condition.  Such outputs get 0.
* Arithmetic is done in floating point; answers are printed with 10 decimals.

## 11 — Palindrome Path
* Reference value used for scoring is `B = 12*b*max(n,m)` computed from the input
  (`b` = number of blank cells), as the statement prescribes; no reference file
  is needed.
* The move string is read from the whole output (leading/trailing whitespace is
  ignored).  Characters must be in `LRUD`, length ≤ 10^6, and the string must be
  a palindrome.  The walk is simulated exactly (blocked/out-of-bounds moves
  stay), and the output is valid iff it ends at the exit and the set of visited
  cells is exactly the set of blank cells.
* `-1` is accepted (100 points) when at least one blank cell is unreachable from
  the start cell: a walk can never leave the start's connected component.
  Conversely, when all blank cells are connected to the start we assume the
  instance is solvable and `-1` scores 0.  For the supplied tests this is exactly
  the intended split (tests 7, 9, 10 contain isolated blank components and are
  impossible; tests 1–6, 8 are connected).  We did not attempt a full
  palindrome-walk existence solver, so a connected-but-unsolvable instance
  would be misclassified (documented limitation).
* An empty answer is a legal empty walk only when it actually visits all blanks
  and ends at the exit (i.e. a one-cell world with start = exit).

## 112 — SphereSpread
* `min_dist` and all coordinates must be finite; exactly `1+3n` numbers are
  required.  A point is accepted iff `|p| <= 1 + 1e-9` (checked as
  `|p|^2 <= (1+1e-9)^2`).
* The claimed minimum is compared with the true minimum of the submitted
  placement using absolute **or** relative error `1e-6`; the submitted claim is
  then used as `X`.
* `R` is stored in `checkers/112/ref/<case>.ref`.  It was produced offline by a
  nearest-pair tangential repulsion optimizer (Fibonacci start + several
  restarts) and equals the minimum distance actually achieved by its own point
  set, hence is always attainable.  The values are therefore strong heuristic
  references, not proven optima.  For the given tests `R` ranges from about
  0.1108 (n≈1000) to 0.3249 (n=123).
* A non-positive `X` scores 0 (a zero maximising objective gets no bonus).

## 145 — Number Loop Construction
* The 12×12 template is hard-coded from the statement.  A clue position must
  contain `0..3` (or `1..3` when the input digit is 1); a blank position must be
  a space.  Lines shorter than 12 characters are padded with spaces on the
  right (harmless: only blank positions can be trailing) and lines longer than
  12 are rejected.  Exactly 12 non-trailing-empty lines are required.
* The number of valid single-loop solutions `c` is counted exactly by a DFS with
  arc-consistency style propagation (clue sums, vertex degrees 0/2, rollback
  DSU for cycle/connectivity) and capped at 6.  The counter was validated
  against exhaustive enumeration on all small grids up to 3×2 and on many
  structured instances.
* Search is bounded (4·10^6 nodes).  If the bound is hit before the count is
  known, the checker conservatively reports the cap (treated as `c>=6`).  For
  typical submissions (0, 1, or many solutions) the search finishes in well
  under a second on this 12×12 template.
* `u` is `(#clue cells holding 1)/56`.  Bucket scores are applied exactly as in
  the statement; the unique-solution bucket uses `E = 56(1-u)`, `A = 44.8`,
  `100` iff `E=0`, retain `50+50u` iff that is ≤60, otherwise
  `min(100, 60+ln(A/E))`.

## 15 — Lexicographically smallest permutation
* Applying the operation is `[P|M|S] -> [S|M|P]` for prefix length `x`, suffix
  length `y`; we require `x>0, y>0, x+y<n` and `m<=4n`.
* For `n=3` the only non-trivial operation is `x=y=1` (swap the ends), so the
  reachable set is `{p, reverse(p)}`; the target is the lexicographically
  smaller of the two.
* For `n>=4` the operation set generates the full symmetric group and the
  sorted permutation is reachable far inside the `4n` budget (verified by BFS
  for n≤9, where the maximum distance is ≤7); the target is taken to be
  `1,2,...,n`.  This is an assumption for very large `n`, but is consistent
  with the `4n` limit and the `2n+1` reference.
* The checker validates that the given sequence transforms `p` into the target
  and scores `m` with `a=2n+1`.  `m=0` earns 100 only when `p` already equals
  the target.

## 210 — Military exercise
* The tail of the input is parsed token-by-token (the sample file splits some
  fighter lines differently from other files; token parsing handles both).
* Simulation semantics used:
  * A fighter may attempt at most one `move` per frame; later `move` lines for
    the same fighter in that frame are ignored.  A move succeeds iff the target
    is in the grid, the fighter has ≥1 fuel, and the target is not an
    undestroyed red base; otherwise the fighter stays and no fuel is spent.
  * `attack` consumes exactly `count` missiles; it is ignored if the fighter has
    fewer missiles, the target is out of grid, absent, or already destroyed.
    Cumulative received missiles ≥ defence destroys the base.
  * `fuel`/`missile` only work while on a blue base and transfer
    `min(count, supply, capacity-current)`; multiple such commands per frame are
    allowed.  Non-positive counts are ignored.
  * Unknown/malformed lines are ignored.  A frame is committed only by an `OK`
    line; a trailing partial frame at EOF is discarded.  At most 15000 frames
    and bounded total input are processed.
  * A red base with `d=0` is considered already destroyed at time 0 (its value
    is therefore included in both `V` and `W`).  This is the literal reading of
    "receives reaches d"; it affects tests 2 and 3 where some `d=0` bases exist.
* `W` is the sum of values of all red bases.  `P_low=100V/W`; if `P_low<=60`
  keep it, otherwise `P=min(100,60+ln(V/(0.6W)))`.  `W=0` gives 0.

## 213 — Sequence Shift
* Output: `x`, `m`, then `m` triples.  Require `1<=x<=n`, `m<=230n`, and for
  every operation `1<=l<=r<=n`, `r-l+1=x`, `d in {0,1}`.  Direction 0 is a left
  cyclic shift, 1 a right cyclic shift.  The final permutation must be
  `1..n`.  Extra tokens are ignored.
* Score uses `T=m`, `a=23n`, with `T=0` earning 100 (only possible when the input
  is already sorted).

## 22 — KOI City new tree
* The original tree is built from the parent list; leaves are the degree-1
  vertices; the outer ring is the cyclic list of consecutive leaves in
  increasing order (if there are two leaves the two ring "edges" coincide and
  are treated as one required pair).
* Output is parsed as `K`, then `K` groups `(size, elements...)`, then `K-1`
  edges.  Require `1<=K<=4N`, `0<=size<=4`, elements in `[1,N]` and distinct.
  The new graph must be a tree: `K-1` edges, no self-loops/duplicates, and
  acyclic + connected (checked by DSU counting successful unions).
* Every required road (tree edge or ring edge) must be contained in at least one
  bag `Xi`; this is checked by enumerating the ≤6 pairs inside each bag.
* For each original vertex `j`, the bags containing `j` must be non-empty and
  induce a connected subgraph of the new tree; this is checked by a BFS that is
  restricted to those bags (linear in the total membership count, ≤4K).
* Score: `L=60*max(0,(5N-K)/(2N))`; if `L<=60` use it, else
  `min(100,60+ln(3N/K))`.

## 225 — Set merging
* Parse `cnt_E`, `cnt_E-n` merges, then `q` required indices.  Require
  `n<=cnt_E<=2.2e6` and `1<=u,v<=cnt'` for the current count `cnt'`.  A merge
  is accepted iff `max(Su) < min(Sv)`.  `min`, `max` and set size are tracked
  exactly.
* Equality of a constructed set with a required interval set is checked with
  size, range minimum, range maximum, and two independent 64-bit XOR hashes of
  the values (prefix XOR for the required intervals, random per-value hashes
  regenerated at run time).  This is exact up to a ~2^-128 collision event.
* Score: `P_low=100(1-cnt_E/2.2e6)`; retain `max(0,P_low)` when ≤60, otherwise
  `min(100,60+ln(880000/cnt_E))`.

## 23 — A=B program
* The program is the contestant output.  It must have at most 1000 non-empty
  lines; trailing empty lines are ignored, internal empty lines are rejected.
  Each line must contain exactly one `=`; both operands must be empty or alnum
  of length ≤3, with an optional leading `(return)` on the right side.
* The tester uses `Tid` to deterministically generate 9 strings `sSt`
  (`s,t` over `a,b,c`) via a SplitMix64 stream.  Length pairs
  `(ls,lt)` are `(2,1),(4,2),(7,5),(12,17),(30,10),(80,40),(200,100),
  (500,200),(700,299)`; some cases force `t` to be a substring, one uses a
  constant character, one uses a long middle substring.  This generator is our
  definition of the per-file tests (the statement does not pin one down).
* Simulation follows the manual exactly: scan lines top-to-bottom, execute the
  first whose left side occurs (empty left side always matches at position 0),
  replace the leftmost occurrence, and stop immediately on a `(return)` line or
  when no line matches.  Execution count must not exceed
  `2*max(2L^2,50)` and string length must stay within `2*(2L+10)`.
* Correctness is all-or-nothing across the generated cases (as the statement
  says the program is correct iff every case is correct); if all are correct the
  file score is the arithmetic mean of the per-case points
  `L=60*max(0,(2C-E)/C)`, `C=max(2L^2,50)`, with the logarithmic upper branch.

## 6 — Worldmap
* Input is `T` scenarios (`N M`, then `M` country pairs).  Output is parsed per
  scenario as `K`, `K` row lengths, then the rows.  Every row length must equal
  `K`, `1<=K<=240`, and every entry must be in `[1,N]`.
* Feasibility checks: every colour appears; the set of unordered colour pairs
  realised by side-adjacent cells equals exactly the input edge set (both
  directions of the two conditions).
* Score per scenario: `L=60*max(0,(6-K/N)/4.5)`; if `L<=60` use it, else
  `min(100,60+ln(1.5N/K))`.  With multiple scenarios the file score is the mean
  of scenario scores; any malformed scenario makes the file 0.  (All supplied
  files have `T=1`.)
