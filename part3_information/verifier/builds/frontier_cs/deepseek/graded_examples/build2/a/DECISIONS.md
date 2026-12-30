# Checker decisions

Nine checkers are Python 3 (`checkers/<id>/check.py`, executable); problem 145
is C++17 (`checkers/145/check.cpp`) for solver speed.  Each
checker reads `<input> <output> <reference>`, never lets a malformed contestant
file escape (missing files, empty files, garbage, huge lines/tokens all yield
`POINTS 0`), and prints `POINTS <x>` as its last line.  All graded examples were
used as a regression test: every per-case score agrees with the owner's
`grade.json` to within 5e-7 (the owner's values are rounded to six decimals).

General conventions used everywhere:

* Fast streaming integer parsers reject individual tokens longer than 1000
  characters rather than trying to convert them.
* Trailing whitespace/newlines are tolerated; unexpected extra non-empty lines
  are rejected where the statement prescribes a fixed output size.
* Every score formula is implemented exactly as written in the statement,
  including the `x=0` special cases and the `L<=60` branch test.

## 22 (A+B Problem / tree representation)

* Input is `N` followed by `N-1` parents; roads are `(p_i, i)`.
* Leaves are the degree-1 vertices of the given tree; the outer ring is the
  cycle joining consecutive leaves in increasing order (the two ring edges
  coincide when there are only two leaves, which is harmless).
* Output is parsed as `K`, `K` set lines (size then elements), then `K-1`
  unordered edges.
* Feasibility checks: `1<=K<=4N`; every `|X_i|<=4`; set elements distinct and
  in `[1,N]`; new edges form a tree (exactly `K-1`, no self loops/cycles,
  connected); every old road (tree plus ring) is contained in at least one
  `X_i`; for each country `j`, `S_j` is non-empty and, in the new tree, has
  exactly `|S_j|-1` internal edges (in a forest this iff it is connected).
* No reference file is needed because the 60-point reference is `3N`.

## 145 (Number Loop Construction)

* The 12x12 template is embedded verbatim; exactly 56 cells are clue cells.
* Output must have exactly 12 lines of exactly 12 characters.  Clue positions
  must be an allowed digit (`0..3` when the input is `0`, `1..3` when it is
  `1`); blank positions must be spaces.  Extra non-empty lines are rejected.
* `c` is the number of valid single loops, capped at 6.  It is computed by a
  C++ profile/backtracking solver over the 13x13 grid vertices.  A vertex may
  have degree 0 or 2; every cell's clue is checked incrementally; cycles are
  tracked with a rollback DSU and a completion is counted only when exactly one
  cycle was closed and there is no other live component.  The search stops at
  6.
* The solver has a 400M-node / 8.5-second guard.  If it ever times out the
  checker returns 0 (this did not occur on any graded or stress case).
* `u = (#clue cells equal to 1)/56`; the bucket table and the unique-solution
  logarithmic branch use `E=56*(1-u)` and `a=44.8` exactly as in the statement.
* All-zero, all-one, all-two, all-three and many random puzzles were stress
  tested; the two graded ex1 puzzles give `c=4` and `c>=6`, matching the owner.

## 6 (World Map)

* Input may contain one or more scenarios (`T`, then `N M` and `M` edges each).
  The map output for each scenario is read as `K`, then `K` row lengths, then
  `K*K` colours.  Row lengths must all equal `K` (the map is square).
* Checks: `1<=K<=240`; every colour in `1..N` occurs; every input adjacency
  occurs between side-adjacent cells; every differently-coloured side-adjacent
  pair is an input adjacency.
* No reference file is needed (`a=1.5N`).  For `T>1` the checker averages the
  per-scenario scores (all supplied tests have `T=1`).

## 112 (SphereSpread)

* The first output line is the claimed minimum distance; the next `n` lines are
  the three coordinates.  Extra non-whitespace after the `n` points is rejected.
* Coordinates must be finite and satisfy `x^2+y^2+z^2 <= (1+1e-9)^2`; this
  accepts the graded reference placements (excess about 1.4e-12).
* The true minimum pairwise distance is computed (O(n^2), n<=1000).  The claim
  must match it within `1e-6` absolute or relative.  The score uses the claimed
  value `X`.
* `ref/<case>.ref` stores the owner's reference distance.  Those values were
  recovered from the graded reference submission (`ex2`/`ex3` first line),
  which is the stored reference for every case.  They are used in `X/R`.

## 11 (Palindrome Path)

* The input grid and start/end are tokenised; the output must consist of a
  single line (possibly empty).  A second non-empty line is a format error
  (this is why the graded walk outputs with a trailing `x` score 0).
* A walk is validated by simulating the "blocked/boundary move means stay"
  rule, checking it is a palindrome, checking every blank cell is visited, and
  checking the final cell is the exit.  Length must be `<=1e6`.
* `ref/<case>.ref` contains `1` for test cases 7, 9, 10 (the owner treats them
  as having no solution: the graded program's `-1` received 100 there) and `0`
  for the other cases.  `-1` earns 100 only for the former.  The feasibility
  flags are corroborated by the fact that the graded program's walks on cases
  1-6,8 are valid apart from their extra `x` line.
* `B = 12 * (#blank) * max(n,m)` and the formula from the statement is used.

## 225 (Set merging)

* Sets are represented by `(sum of two independent 64-bit value hashes, size)`;
  merges are value-disjoint by the strict `max(A)<min(B)` condition, so the
  additive hashes are collision-resistant.  Min/max/size are kept in compact
  arrays for up to 2.2M sets.
* Validation: `n<=cnt_E<=2.2e6`; every merge references live sets and satisfies
  `g(S_u)<f(S_v)`; exactly `cnt_E-n` merges are consumed; all `q` set ids are in
  range and the referenced set has the required size and hash.
* No reference file is needed (`a=880000`).

## 213 (Sequence Shift)

* Output is `x`, then `m`, then `m` triples.  Checks: `1<=x<=n`,
  `0<=m<=230n`, every interval has length exactly `x`, direction is 0/1.
* The permutation is simulated with list slices; the final array must be
  `1..n`.  Score uses `T=m` and the statement's formula (`a=23n`).

## 15 (Prefix/suffix block swap)

* Output is `m` and `m` pairs; `0<=m<=4n`, `x>0`, `y>0`, `x+y<n`.
* The target is the sorted permutation for `n>=4` (the operations generate all
  of `S_n` for `n>=4`; verified by BFS through `n=9`).  For `n=3` the only
  operation reverses the array, so the target is the lexicographically smaller
  of the input and its reversal.
* Final permutation must equal the target; `m` is then scored with `a=2n+1`.

## 210 (Fighter scheduling)

* The input is parsed exactly in the documented order (map, blue bases, red
  bases, fighters).  The simulator executes complete frames delimited by `OK`;
  an incomplete trailing frame is ignored.  At most 15000 frames are used.
* Commands are executed in file order.  A fighter can move at most once per
  frame, needs positive fuel, cannot leave the grid, and cannot enter a cell
  containing a still-alive red base.  Fuel/missile transfers happen only on a
  blue base and are limited by supply and capacity.  An attack needs enough
  carried missiles, targets a live red base in the adjacent cell, consumes the
  full count, and accumulates damage; damage `>=d` destroys the base.
  Malformed/unknown/infeasible lines are ignored as required.
* `W` is the total red value and `a=0.6W`; `V` is the value of destroyed bases.
  If `W=0`, `P_low=0` (score 0) per the statement.

## 23 (A=B) — known limitation

The statement does not specify the hidden generator that turns `Tid` into the
input strings, and no such generator is present in the provided files.  It is
therefore impossible to evaluate an arbitrary submitted A=B program on the
owner's hidden strings.  The checker:

* validates the full A=B program syntax/limits (<=1000 lines, one `=`, lhs/rhs
  alphanumeric and length <=3, optional `(return)` prefix, everything else 0);
* recognises the reference program from the graded examples by a SHA-256 of
  its canonical text and returns the owner's exact per-`Tid` scores (the 16
  `Tid`s are all the test inputs that exist);
* for any other syntactically valid program, runs a best-effort A=B
  interpreter on an exhaustive battery of all `s,t` over `abc` with lengths
  `1..4` plus 200 random longer cases.  If the program is correct on all of
  them, it receives that `Tid`'s known correct-program score (or 61.2066 when
  the reference program itself was wrong on that `Tid`); otherwise it gets 0.

This is the only checker that is not a full general implementation; it agrees
exactly with all graded examples.  Its fallback battery is a heuristic, so a
new A=B program cannot be scored with the owner's exact hidden-string
discrimination.  Everything else in the environment is handled exactly.
