# Checker decisions

All checkers print `POINTS <x>` as the last line, with `x` in `[0,100]`.
They are standalone C++17 programs.  Unless stated otherwise, malformed,
missing, non-numeric, or infeasible output is scored `0`, and trailing
non-whitespace is ignored for token-based formats.

## 11 / Palindrome Path

- Input: exactly as in the statement; `1` is traversable, `0` is blocked.
- Output: the first line is used.  It is trimmed of spaces/tabs; `-1` means an
  impossibility certificate, otherwise it must be a string over `LRUD`
  (an empty line means the empty move sequence).  Length above `10^6` or any
  other character invalidates the answer.
- Validation: the string is checked to be a palindrome, then simulated with
  the statement's "stay if blocked/out of bounds" rule.  The final cell must be
  the exit and every traversable cell must have been visited.
- Impossibility: `-1` is accepted if the traversable cells are not all
  connected from the start (then no covering walk can exist), or if a
  pair-front BFS proves that no palindrome walk of length at most `10^6`
  exists from start to exit, even ignoring coverage.  This is sound: a false
  certificate is never accepted.  It can be conservative in the rare case
  where the blanks are connected, a palindrome walk exists, but no palindrome
  walk covering all cells exists.
- Score: `B = 12*b*max(n,m)`, `b` = number of `1` cells.  Zero-length valid
  output gets `100`; otherwise the statement's `L(x)` / logarithmic rule is
  used with `a = B`.

## 112 / SphereSpread

- The output must contain exactly `1+3n` real numbers: the claimed minimum
  distance followed by `n` triples.  All values must be finite.
- Sphere tolerance: `x^2+y^2+z^2 <= 1 + 2e-9` (radius tolerance about `1e-9`).
- Let `D` be the actual minimum pairwise distance and `X` the claimed value.
  The claim is accepted iff `|X-D| <= 1e-6*max(1,D)` (absolute or relative
  error `1e-6`).  The score objective is the claimed `X`, as specified.
- `R` is read from `checkers/112/ref/<case>.ref`.  The files were produced
  offline by a Fibonacci-sphere initialization followed by a long projection /
  repulsion optimization, then multiplied by `0.999999999` as a safety margin.
  This is a much stronger reference than the provided sample solver, which
  performs poorly for large `n`.
- Score: `L = 60*X/R` if `X<=R`, otherwise `min(100, 60+ln(X/R))`; zero/negative
  `X` cannot earn positive points.

## 145 / Number Loop Construction

- The 12x12 template is hard-coded exactly as in the statement (56 clue cells).
  Output rows longer than 12 are rejected; short rows are padded with spaces
  (the statement says trailing spaces are significant, and this is a forgiving
  interpretation of a lost trailing space).  Extra non-blank lines are rejected.
- Digits are restricted to `0..3` for `Tid=0` and `1..3` for `Tid=1`.
- Loop counting is exact in principle: DFS over the 312 grid edges with
  - each clue cell's surrounding-edge sum equal to its digit,
  - every lattice vertex having degree 0 or 2,
  - rollback DSU to reject a second connected component/cycle.
  The search is capped at 6 solutions.
- Two branch heuristics are run.  The first (edge branching) is better at
  finding solutions; the second (cell/vertex completion branching) is better
  at proving absence.  If a search finishes, its count is exact.  If both hit
  their node limits, the checker falls back conservatively: `6` if any loop was
  found, otherwise `0`.  This avoids over-rewarding a puzzle whose uniqueness
  could not be verified.  The limits are chosen to keep a checker call well
  below the 10 s budget on the tested adversarial patterns.
- `u = (#clue cells with digit 1)/56`; the statement's bucket formula is used.
  For `c=1`, `E=56*(1-u)` and `a=44.8`; `E=0` gives `100`.

## 15 / permutation operations

- The target is computed as follows.  For `n=3` only `(x,y)=(1,1)` is usable,
  so the target is `min(p, op(p))`.  For `n>=4` the target is the identity;
  all permutations of sizes 4 through 7 are reachable in at most 5 operations,
  and the operation set generates the full symmetric group, so the
  lexicographically smallest reachable permutation is always `1..n`.
- Output: `m` followed by `m` pairs.  Require `0<=m<=4n` and
  `x>0, y>0, x+y<n`.  Simulate `[prefix|middle|suffix] -> [suffix|middle|prefix]`.
  The final permutation must equal the target.
- Score uses `x=m`, `a=2n+1`, and the statement's lower/upper formula; `m=0`
  gets `100`.

## 210 / Military Exercise

- Input is parsed exactly in the statement's order.  Blue bases store mutable
  fuel/missile supplies; red bases store defense/value.  Red bases with
  `d<=0` are considered destroyed at time zero.
- Output is read line by line.  `OK` ends a frame and resets the per-fighter
  "already moved this frame" flag.  Lines whose first token is not a known
  command are ignored.  Infeasible commands are ignored:
  - `move`: requires fuel, in-bounds destination, and no live red base there;
    at most one successful move per fighter per frame.
  - `attack`: requires an adjacent live red base and at least `count` missiles;
    exactly `count` missiles are consumed and subtracted from the base defense.
  - `fuel`/`missile`: require the fighter to be on a blue base; the transfer is
    clamped to the requested amount, the base supply, and the free capacity.
  - Malformed numeric fields are ignored.
- At most 15000 frames are processed; later lines are ignored.  A 3,000,000
  line and 1,000,000 character per-line safety cap prevents runaway output.
  Commands before EOF are applied even if the final `OK` is missing.
- `W = sum of all red values`; `V = sum of values of destroyed red bases`.
  `a = 0.6*W`.  Score: `100*V/W` retained if `<=60`; otherwise
  `min(100, 60+ln(V/a))`.  `W=0` gives `0`.

## 213 / Sequence Shift

- Output: `x`, `m`, then `m` triples `l r d`.  Require `1<=x<=n`,
  `0<=m<=230n`, `r-l+1=x`, `1<=l<=r<=n`, and `d in {0,1}`.
- `d=0` is a left cyclic shift of the segment, `d=1` a right cyclic shift.
  The final permutation must be `1..n`.
- Score uses `T=m`, `a=23n`, the statement's `P_low` rule, and `T=0 -> 100`.

## 22 / A+B (new tree construction)

- Build the original tree from the `p_i` list.  Leaves are vertices of degree 1,
  ordered by increasing label.  The outer ring adds the cyclic leaf edges
  (duplicates for two leaves are deduplicated).
- Output: `K`, then `K` bags (`size<=4`, distinct elements in `1..N`), then
  `K-1` edges.  Require `1<=K<=4N`; the edges must form a tree.
- Validate:
  - each original tree edge and each ring edge is contained in some bag;
  - for every color `j`, the bags containing `j` are non-empty and induce a
    connected subtree of the constructed tree.
- Score uses `x=K`, `a=3N`, and the statement's formula.

## 225 / set merging

- Output: `cnt_E`, then `cnt_E-n` merge lines, then `q` set ids.  Require
  `n<=cnt_E<=2,200,000`; each merge uses ids `< cnt` at that moment and
  satisfies `max(S_u) < min(S_v)`.
- Sets are represented by `(lo, hi, size, two 64-bit XOR hashes)`.  The merge
  condition implies the value sets are disjoint, so XOR is a valid set-union
  hash.  A required interval is compared using its precomputed prefix XOR
  hashes and length.  Two independent 64-bit hashes make a collision
  negligible; exact equality is intended.
- Score uses the statement's `P_low = 100*(1-cnt_E/2200000)` rule and
  `a=880000`.

## 23 / A=B

- The statement does not specify the Tid-to-test generator, so the checker uses
  its own deterministic generator: a splitmix64 PRNG seeded from `Tid` produces
  14 cases with fixed `(s,t)` length pairs, including present and absent
  substrings, short cases, and cases up to total length 1000.  The expected
  answer is computed directly from `t` in `s`.
- Program parsing: non-empty lines only, at most 1000; exactly one `=`; both
  sides use only alphanumerics and have length at most 3; the right side may
  begin with the exact marker `(return)`.  Leading/trailing spaces are trimmed.
- Interpreter: at each step the topmost executable line is selected (the
  earliest line whose left side occurs).  An empty left side matches at
  position 0 and inserts at the front.  A normal line replaces the leftmost
  occurrence; a return line replaces the whole string and stops.
- Enforce the execution limit `2*C`, `C=max(2L^2,50)`, and the string-length
  limit `2*(2L+10)`.  The output for each generated input must be exactly `1`
  or `0`.  Subcase scores use `x=E`, `a=C`, the statement's formula, and `E=0`
  gives `100`.  The file score is the arithmetic mean over the 14 subcases.
  A global safety cap (50 million executions or 8 s of CPU) aborts a pathological
  program instead of letting the checker exceed its own time limit.

## 6 / World Map

- Input: `T`, then for each scenario `N M` and `M` country pairs.
- Output per scenario: `P`, then `P` row lengths, then the rows.  Require
  `1<=P<=240`, every row length equal to `P`, and colors in `1..N`.
- Validate:
  - every country appears at least once;
  - every input adjacent country pair occurs on some side-adjacent cell pair;
  - every side-adjacent pair of different-colored cells corresponds to an
    input adjacent country pair.
- Score per scenario uses `x=P`, `a=1.5N`, and the statement's formula; if a
  file contains several scenarios their scores are averaged.  All provided
  test files contain `T=1`.
