# Checker decisions

All checkers print `POINTS <x>` as their last output line.  Unless noted otherwise, any malformed, incomplete,
non-finite, or infeasible output is scored 0.  Token parsing is whitespace based, so ordinary trailing spaces and
newlines are accepted.  Numeric scores are computed with double precision and clamped to [0,100].

## 11 -- Palindrome Path

- Output is read as one move string; only `L,R,U,D` are accepted.  A trailing CR/LF is removed, but embedded
  newlines/whitespace or any other character invalidate the output (this is why the graded `ex1` outputs with
  an extra `x` line score 0).
- A path is simulated exactly as in the statement: a blocked/out-of-grid move keeps the current cell.  The path
  must visit every `1` cell, end at `(er,ec)`, have length at most `10^6`, and be a palindrome.
- `-1` is accepted as a 100-point impossibility certificate only for test files that the owner's grading shows
  to be impossible (cases 7, 9, 10).  This is stored in `ref/<case>.ref` as `IMPOSSIBLE`.  On all other files
  `-1` scores 0.  This is the one part of this checker that relies on per-test precomputation rather than a
  general impossibility algorithm.
- Scoring uses `B = 12 * (#blank) * max(n,m)` and the statement's piecewise lower/upper-band formula.

## 112 -- SphereSpread

- Requires at least `n` points; extra tokens are ignored.  Coordinates must be finite and satisfy
  `x^2+y^2+z^2 <= 1 + 1e-9` (absolute tolerance).
- The actual minimum pairwise distance is computed in `O(n^2)` and compared with the claimed first line using
  `abs(error) <= 1e-6 * max(1, actual_distance)`.
- The reference distance `R` is stored in `ref/<case>.ref`.  It was recovered from the fully precise
  reference placement in the owner's `ex2` outputs (equivalently, it is the `R` that reproduces the graded
  `ex1` scores under the stated formula).
- A zero claimed distance is not given any special full-score treatment: it scores 0.

## 15 -- Lexicographic sorting by block swaps

- The target is the identity permutation.  The operation `[A|B|C] -> [C|B|A]` was verified on the graded
  outputs; the grader's intended optimum for all supplied tests is the sorted permutation.
- Parsing: `m` must satisfy `0 <= m <= 4n`; exactly `m` pairs must be present; each pair must satisfy
  `x>0, y>0, x+y<n`.  Extra tokens are ignored.
- After simulation the permutation must equal `1..n`.  Scoring is `a=2n+1` with the statement's lower/upper
  formula; `m=0` on an already sorted input gives 100.

## 210 -- Military exercise simulation

- Full simulator for movement, fuel/missile transfer, attacks, base supplies, capacities, destroyed bases, and
  the 15000-frame limit.  Commands with the wrong arity, unknown verbs, invalid ids/directions, insufficient
  fuel/missiles, or illegal targets are ignored, as required by the statement.
- A successful move costs 1 fuel; an unsuccessful move leaves the fighter in place and costs no fuel.  A
  destroyed red base is passable; a live red base is not.  A base with defense `d=0` starts alive (the graded
  data confirms this interpretation) and is destroyed by the first successful attack.
- `W` is the sum of all red-base values; `V` is the sum over destroyed bases.  `P_low = 100*V/W`; for
  `P_low > 60` the upper band uses `r = V/(0.6W)`.  `W=0` scores 0.
- Reproduction against all 30 graded outputs is exact.

## 213 -- Sequence Shift

- Parsing: `1 <= x <= n`, `0 <= m <= 230n`, and exactly `m` triples.  Every triple must have
  `1 <= l <= r <= n`, `r-l+1 == x`, and `d in {0,1}`.  Extra tokens are ignored.
- Left/right cyclic shifts are simulated directly.  The final permutation must equal `1..n`.
- `T=0` on an already sorted input scores 100; otherwise the statement's `P_low`, lower-band, and
  `r=23n/T` upper-band formulas are used.

## 22 -- Rebuilding KOI City

- The original tree and the outer ring (leaves in increasing order, cyclically) are constructed from the input.
- Output validation: `1 <= K <= 4N`; each `Xi` has size `0..4` with distinct in-range elements (empty sets are
  allowed because the statement only requires `|Xi|<=4`); the `K-1` new edges must form a simple tree on
  `1..K` (no self loops, duplicates, or cycles; all vertices connected).
- Coverage: every original tree edge and every outer-ring edge must be contained in some `Xi`.
- For every original vertex `j`, `Sj = {i : j in Xi}` must be non-empty, and in the new tree the induced
  subgraph on `Sj` must be connected.  Since the new graph is a tree, this is checked exactly by
  `#induced_edges == |Sj|-1`.
- Scoring uses `a=3N` and `L=60*max(0,(5N-K)/(2N))`.

## 225 -- Set merging

- Parses the declared `cnt_E` (`n <= cnt_E <= 2.2e6`) and exactly `cnt_E-n` merge lines.  Every merge is
  validated using stored minima/maxima: both ids must refer to sets that already exist and
  `max(Su) < min(Sv)`.
- Required sets are checked exactly in size and probabilistically in membership using a 128-bit signature
  (XOR of splitmix64 hashes plus a second sum hash).  The signature of each required range is compared with a
  prefix-hash of the permutation values in `[l,r]`.  Collision probability is negligible.  No adversarial
  collision resistance is provided.
- Scoring uses the statement's `P_low = 100*(1-cnt_E/2200000)` and the `a=880000` logarithmic upper band.

## 23 -- A=B

- The statement does not specify the owner's `Tid -> test strings` generator, so the reference test sets were
  reconstructed from the graded evidence.  For each test file `ref/<case>.ref` stores a weighted list of
  `sSt` inputs and expected answers.
- A full A=B interpreter is used: program syntax (one `=`, at most 1000 instructions, `string1/string2`
  length at most 3, allowed character set), leftmost-match execution order, `(return)` semantics, the
  `2*C` execution limit with `C=max(2L^2,50)`, and the `2*(2L+10)` in-flight string-length limit.
- All tests are run; if any test gives a wrong output or violates a limit the file scores 0.  Otherwise the
  per-test scores use `P=100` for `E=0`, the lower band `60*max(0,(2C-E)/C)` when it is at most 60, and
  `min(100,60+ln(C/E))` otherwise; the file score is the mean.
- The reference sets were calibrated so that the three graded programs reproduce the owner's per-case points
  exactly (to better than `1e-9`).  This is the least general checker: it is a valid A=B checker on a
  reconstructed, representative test set rather than the unknown original generator.

## 6 -- World Map

- Input can contain multiple scenarios `T`; output is parsed scenario by scenario.
- Validation: `1 <= K <= 240`; the map must be exactly `K x K` (the second line must contain `K` lengths, all
  equal to `K`); colors must be in `1..N`; every color must appear.
- The set of unordered color pairs occurring on side-adjacent cells must equal exactly the input adjacency set
  (no missing pairs and no extra pairs).
- Scoring uses `a=1.5N` and `L=60*max(0,(6-K/N)/4.5)`.

## 145 -- Number Loop Construction

- The 12x12 template was taken from the statement; all 56 `?` cells must contain a digit allowed by `Tid`
  (`0..3` for input 0, `1..3` for input 1), and all other cells must be spaces.  Lines must have exactly 12
  characters; nonzero-length extra lines invalidate the output.
- The number of valid loops is counted by a backtracking Slitherlink solver with:
  clue cardinality propagation, vertex degree ∈ {0,2} propagation, cell-pattern branching (minimum remaining
  values), and early rejection/closure when a cycle appears.  Counting stops at 6.
- A safety guard aborts the search after 30 million nodes or 8.5 seconds and classifies the puzzle as `c>=6`
  (the low-scoring bucket) so the checker cannot hang.  This guard is not reached by the supplied tests.
- Scoring uses the statement's buckets for `c=0..6` and the unique-solution deficit formula with `A=44.8`.

## Known limitations

- Problem 11 uses precomputed impossibility flags for the supplied tests; it does not prove impossibility.
- Problem 145's solver has a node/time fallback that could misclassify a pathologically hard puzzle.
- Problem 23's test generator is reconstructed/calibrated, not the original unknown generator.  It is exact on
  the graded evidence but may not mimic the owner's scores for arbitrary new A=B programs.
- Problem 225 uses high-probability rather than information-theoretically exact set equality.
