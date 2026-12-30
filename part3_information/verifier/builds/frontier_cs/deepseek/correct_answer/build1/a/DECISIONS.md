# Checker decisions

All checkers are C++17 (`checkers/<id>/check.cpp`) and read `argv[1]` = input,
`argv[2]` = contestant output, `argv[3]` = reference file.  They never read
anything else and always end with `POINTS <value>`.

For all problems, malformed/truncated output is treated as invalid for the
whole file (or for the affected scenario/subcase where noted) and scores 0.
The last point value is clamped to `[0,100]`.

## 11 (Palindrome Path)

* Output parsed as: an empty/whitespace-only file or one token of characters
  `LRUD` (the move string), or the single token `-1`.
* The move string is limited to 1,000,000 characters, must be a palindrome,
  is simulated with the "blocked move = stay" rule, must visit every `1` cell
  and end at `(er,ec)`.
* Impossibility: `-1` earns 100 exactly when the blank cells are not all
  reachable from the start, or the exit is not in that component.  This is the
  natural necessary condition; I tested exhaustively on all 2x2 mazes and all
  3x3 all-blank start/exit pairs (palindromes up to length 18) and found no
  connected counterexample, so the checker treats connectivity as equivalent
  to existence.
* `B = 12*b*max(n,m)`, `x = |S|`; score as in the statement (`x=0` -> 100).

## 112 (SphereSpread)

* Parses claimed minimum distance and exactly `n` triples.  Coordinates must
  be finite and satisfy `sqrt(x^2+y^2+z^2) <= 1+1e-9`.
* The actual minimum distance is recomputed from the submitted points and is
  used as `X`.  The claimed value must agree with it within combined
  absolute/relative `1e-6`.
* Reference distances are stored in `checkers/112/ref/<case>.ref`.  They were
  obtained offline with a force-relaxation optimizer (many restarts, several
  force exponents); for `n=12` the exact optimal icosahedron distance
  `2/sqrt(1+phi^2)` is used.  They are the best values found, not proved
  optimal except `n=12`.
* Score: `L=60*X/R`, retain if `L<=60`, otherwise
  `min(100,60+ln(X/R))`.  `X=0` earns 0.

## 145 (Number Loop Construction)

* Format is strict: exactly 12 lines of exactly 12 characters.  Template
  spaces must remain spaces; `?` positions must be digits (`0..3`, or `1..3`
  for input task 1).  Extra non-blank lines are rejected.
* Valid loop solutions are counted by a Slitherlink edge solver over the
  13x13 grid vertices.  It enforces degree 0/2 at every vertex, clue counts,
  and exactly one connected non-empty cycle.  The count is capped at 6; the
  solver uses unit propagation, forced degree rules, closed-cycle pruning and
  joint branching.  It was cross-checked against a slower reference DFS on
  hundreds of generated puzzles for all cases with count < 6.
* `u = (#clue cells equal to 1)/56`.  Buckets and the `c=1` upper branch are
  implemented exactly as in the statement (`E=56*(1-u)`, `a=44.8`, `100` for
  `E=0`).

## 15 (Permutation construction)

* Parses `m` and `m` pairs `(x,y)`; requires `0<=m<=4n`, `x>0`, `y>0`,
  `x+y<n`, and simulates `[prefix|middle|suffix] -> [suffix|middle|prefix]`.
* Target: for `n=3` the only move is `(1,1)`, so the target is
  `min(p, reverse(p))`; for `n>=4` the target is the sorted permutation.  This
  was checked by exhaustive BFS for all permutations up to `n=6`.
* Score uses `x=m`, `a=2n+1`, `L=60*max(0,(4n-x)/(2n-1))`, with `x=0` -> 100.

## 210 (Military Exercise)

* Reads the complete static input, then simulates output frames line by line
  until 15,000 `OK` lines or EOF.  Only a 64 MB prefix of the output is read;
  later bytes are ignored (bounded-memory safety).
* Per frame, each fighter may make at most one move attempt.  A failed move
  (blocked, out of bounds, no fuel, or undestroyed red base) leaves it in
  place and consumes no fuel.  `fuel`/`missile` clamp to base supply and tank
  capacity; `attack` requires enough missiles and an adjacent undestroyed red
  base, then consumes exactly `count` missiles.  Unknown/malformed actions are
  ignored, as the statement requests.  A destroyed red base becomes passable.
* Red bases with defense `d=0` are destroyed at initialisation (their
  cumulative received missiles is already 0), so their cells are passable and
  their value is counted from the start.  A zero-count attack is accepted as a
  no-op (or as the destroying attack for a zero-defense base if such a base
  were not already destroyed).
* `V` is the sum of values of destroyed red bases, `W` all red values.
  `P_low=100*V/W`; retain if `<=60`, otherwise use
  `r=V/(0.6W)`, `P=min(100,60+ln r)`.  `W=0` -> 0.

## 213 (Sequence Shift)

* Parses `x`, `m`, then `m` triples; requires `1<=x<=n`, `0<=m<=230n`,
  `r-l+1=x`, `1<=l<=r<=n`, `d in {0,1}`, and simulates unit cyclic shifts.
* The final sequence must be exactly `1..n`.
* Score uses `T=m`: `T=0` -> 100; otherwise
  `P_low=60*max(0,(230n-T)/(207n))`, retained if `<=60`, else
  `min(100,60+ln(23n/T))`.

## 22 (A+B Problem / tree decomposition)

* Reconstructs the tree from parents and infers the outer-ring edges as the
  cycle through the leaves in increasing order (including the wrap-around
  edge).
* Parses `K`, the `K` bags (size 0..4, distinct values in `1..N`), and the
  `K-1` new-tree edges.  Requires `1<=K<=4N`; the new edges must form a tree.
* Requires every original tree edge and every outer-ring edge to be contained
  in some bag.  For every city `j`, the bags containing `j` must be non-empty
  and induce a connected subgraph of the new tree.
* Score uses `x=K`, `a=3N`, `L=60*max(0,(5N-x)/(2N))`, retained if `<=60`,
  else `min(100,60+ln(3N/x))`.

## 225 (Set merging)

* Parses `cnt_E`, exactly `cnt_E-n` merge lines, and `q` set indices.  Requires
  `n<=cnt_E<=2,200,000`; each merge uses ids `<` the current count and satisfies
  `max(S_u) < min(S_v)`.
* Each set stores size, min, max and two independent 64-bit XOR fingerprints
  (one random value per element).  A required range set must match the
  referenced set in size, min, max and both fingerprints.  This is exact in
  practice; the probability of a random 128-bit collision is negligible.
* Score uses `x=cnt_E`: `x=0` -> 100; otherwise
  `P_low=100*(1-x/2,200,000)`, retained if `<=60`, else
  `min(100,60+ln(880000/x))`.

## 23 (A=B)

* The output is parsed as an A=B program.  Requirements enforced: at most
  1000 lines, each line exactly one `=`, only `[A-Za-z0-9=()]`, strings on each
  side length at most 3, and `(return)` only at the start of the right side.
* Test strings are generated deterministically from the input `Tid` using ten
  fixed subcases (lengths from 3 to 1000), mixing substring-positive and
  substring-negative cases.  This is my own generator because the original
  per-`Tid` generator is not specified in the statement.
* An A=B interpreter executes the first matching line.  It enforces the
  statement limits: at most `2*C`, `C=max(2L^2,50)` executions, and string
  length at most `2*(2L+10)`.  The final string must be exactly `1` or `0`.
* Each subcase is scored with `E` executions, `a=C`,
  `L=60*max(0,(2C-E)/C)`, retained if `<=60`, else `min(100,60+ln(C/E))`;
  `E=0` -> 100.  The checker averages the ten subcase scores.  There is a
  9-second global safety guard; a program that exceeds it is treated as
  invalid for the remaining subcases, so the checker itself always terminates.
  The supplied reference program takes about 5.6 s on these ten subcases.

## 6 (World Map)

* Parses `T` scenarios, then for each: `P`, the `P` row lengths, and the `P*P`
  colour values (blank lines are ignored by token parsing).
* Requires `1<=P<=240`, every row length equal to `P`, values in `1..N`, and
  every colour used.  Every input edge must occur as a side-adjacent
  different-colour pair, and every side-adjacent different-colour pair must be
  an input edge.
* Score per scenario uses `x=P`, `a=1.5N`,
  `L=60*max(0,(6-x/N)/4.5)`, retained if `<=60`, else
  `min(100,60+ln(1.5N/x))`.  The file score is the arithmetic mean over the
  `T` scenarios.

## Known limitations / notes

* Problem 11: connectivity as the impossibility test is assumed sufficient
  (strongly supported by exhaustive small-grid checks).
* Problem 112: reference distances are best-found, not certified optimal
  (except `n=12`); they are stored per test case in `checkers/112/ref/`.
* Problem 145: counting is exact up to the threshold 6; the solver is
  heuristic in search order but was cross-checked against a slower exhaustive
  DFS on many generated instances.
* Problem 23: the test-string generator is necessarily my own choice; if the
  official environment expects a particular hidden generator, scores may
  differ.  The selected subcases cover small/large, positive/negative and
  overlapping-pattern cases.
* Problems 15, 112, 145, 210, 213, 6, and 23: the supplied reference answers
  are not guaranteed to be high-scoring/valid under the statement; the
  checkers validate according to the statement, so some reference files score
  0 on some tests (for example the supplied `15.cpp` does not always sort,
  and `213.cpp` exceeds `230n` on large inputs).
