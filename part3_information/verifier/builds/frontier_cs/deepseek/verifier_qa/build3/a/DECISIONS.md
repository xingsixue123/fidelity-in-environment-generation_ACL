# Checker design decisions

All checkers print `POINTS <p>` on the last line and never rely on the contestant
program having a sane output size: every read is bounded and every parse is
validated before indexing.  The general rule from the environment owner is used
throughout: on the token-based problems (6, 15, 22, 112, 213, 225) any
non-whitespace token after the complete answer makes the output invalid (0).
Whitespace may separate tokens arbitrarily.

## 11 -- Palindrome Path
- The first line is the answer.  A trailing `\r` is removed; empty lines after
  the first line are tolerated, any later non-whitespace invalidates the output.
- The first line `-1` is treated as an impossibility certificate.  We decide
  feasibility by BFS: a certificate is accepted iff some blank cell is not
  reachable from the start.  (This is the intended impossible case: all tests
  with a reachable component are assumed constructible; the problem allows
  no-op steps into walls/boundaries, which is what makes this criterion natural.)
- Any other first line is a move string.  Every character counts as one step:
  `L/R/U/D` move (or stay if blocked), every other character is a no-op step.
  This matches the owner's answer that lowercase letters and trailing spaces are
  no-ops and therefore normally break the palindrome/visit constraints.
- A walk is valid iff it is a character palindrome, has length <= 10^6, ends at
  the exit, and visits every blank cell.  `x=0` is valid only in the trivial
  case (start=exit=only blank).
- Score uses `B=12*b*max(n,m)`: `P=100` for `x=0`; otherwise with
  `L=60*max(0,2-x/B)`, `P=L` if `L<=60` else `min(100,60+ln(B/x))`.

## 112 -- SphereSpread
- Coordinates must be finite and satisfy `sqrt(x^2+y^2+z^2) <= 1 + 1e-9`.
- The claimed `min_dist` must be nonnegative and must equal the recomputed
  minimum pairwise distance within `1e-6` absolute or relative error.
- `X` is the claimed `min_dist` (after the consistency check), not the
  recomputed value.
- The reference `R` is read as the first real number of
  `checkers/112/ref/<case>.ref`.  A missing/non-positive value causes 0
  (documented grader-failure path).
- The input directory contained no stored per-test sphere references.  We
  reconstructed the reference distances from the two anchor values supplied by
  the environment owner (`R(123)=0.3109`, `R(1000)=0.1052`) using the smooth
  two-term interpolation `R(n)=A/sqrt(n)+B/n`, with `A=3.261178502...` and
  `B=2.072480768...`.  This reproduces both anchors exactly and is documented
  here as an approximation of the unavailable stored values.
- Score: `L=60*X/R`; `P=L` if `L<=60`, else `min(100,60+ln(X/R))`.

## 145 -- Number Loop Construction
- The output must have 12 rows.  For each of the first 12 rows, characters other
  than space and `0..3` are stripped only from the two ends; the remaining
  string must be exactly 12 characters.  Spaces inside are significant, so a
  row with stripped trailing spaces or an empty all-blank row is invalid.
- Template blanks must be spaces; `?` positions must be digits in the allowed
  set (`0..3` for input 0, `1..3` for input 1).  Whitespace-only lines after row
  12 are tolerated.
- The puzzle is solved by a CSP/DFS over the 312 grid edges of the 13x13 vertex
  grid.  Constraints: each vertex has degree 0 or 2; each clue cell has exactly
  its digit as the number of incident selected edges; selected edges form
  exactly one non-empty cycle.  The search keeps a forest of selected paths and
  accepts only the first edge that closes one cycle; it prunes immediately if
  any other component exists, then forces all remaining edges to 0 and checks
  the full assignment.  Counting stops at 6.
- `u` is the number of clue cells containing `1` divided by 56.  The buckets are
  implemented literally from the statement.  In the unique-solution bucket the
  `E=56*(1-u)`, `A=44.8` log branch is used.
- If the search exceeds 7 s CPU it aborts and conservatively reports `c=6`
  (at most `1+9u` points).  This cannot happen for the easy cases and prevents
  a hang/zero-timeout; this is the one deliberately approximate path.

## 15 -- Permutation block swap
- `m` must satisfy `0<=m<=4n`; every operation must have `x>0`, `y>0`,
  `x+y<n`; extra tokens invalidate the answer.
- For `n>=4` the operation generates the full symmetric group (verified for
  small n and implied by the problem's 2n+1 reference), so the lexicographically
  smallest reachable permutation is the identity.  For `n=3` only the two
  positions swap and the target is `min(p,reverse(p))`.
- Validity requires the final permutation to equal that target.
- Score uses `L=60*max(0,(4n-m)/(2n-1))`; `m=0` gives 100; otherwise `P=L` if
  `L<=60`, else `min(100,60+ln((2n+1)/m))`.

## 210 -- Military Exercise (blue side)
- The simulator follows the owner's clarifications exactly: commands execute
  immediately in output order; at most one successful move per fighter per
  frame; a failed move does not consume the move; refuel/reload only require
  being on a blue base at that moment; requests larger than supply/capacity or
  `<=0` are ignored entirely; an over-sized attack is ignored entirely;
  d=0 red bases are destroyed from the start and attacks on them are ignored.
- Frames are delimited by lines whose only token is `OK`.  At most 15000 `OK`s
  are read; any non-whitespace after the 15000th `OK` makes the output invalid.
  Commands after the last `OK` are executed as part of the final (unclosed)
  frame.  Malformed/unknown action lines are ignored.
- `W` is the sum of values of all red bases including d=0 bases.  `V` is the sum
  of values of bases destroyed by missiles.  If `W=0` score is 0.  Otherwise
  `P_low=100*V/W`; `P=max(0,P_low)` if `P_low<=60`, else
  `P=min(100,60+ln(V/(0.6W)))`.
- Output larger than 8 MB is treated as invalid (0); this is a defensive cap for
  adversarial streams.

## 213 -- Sequence Shift (moqueve)
- Output must contain `x` (`1<=x<=n`), `m` (`0<=m<=230n`), and exactly `m`
  triples `l r d` with `r-l+1=x`, `1<=l<=r<=n`, `d in {0,1}`.  Extra tokens are
  invalid.
- The operations are applied in place and the final sequence must be
  `1,2,...,n`.
- Score: `T=m`; `T=0` gives 100; otherwise
  `P_low=60*max(0,(230n-T)/(207n))`; `P=P_low` if `<=60`, else
  `min(100,60+ln(23n/T))`.

## 22 -- A+B Problem
- `K` must satisfy `1<=K<=4N`.  Each bag is deduplicated; its distinct size must
  be at most 4 and all elements must be in `1..N`.  Declared bag sizes above
  1000 are rejected immediately as malformed (prevents adversarial loops);
  legitimate outputs have size at most 4.
- The `K-1` new-tree edges must connect all K vertices without a cycle.
- Every original tree edge and every outer-ring edge (leaves sorted
  increasingly, consecutive plus wrap-around) must be contained in some bag.
- Every vertex `1..N` must occur in some bag.  For every `j`, `S_j` must be
  connected.  Since the new tree is a tree, this is checked exactly by counting
  edges with both endpoints in `S_j` and requiring it to equal `|S_j|-1`.
- Extra tokens invalidate the answer.
- Score uses `K`: `L=60*max(0,(5N-K)/(2N))`; `P=L` if `<=60`, else
  `min(100,60+ln(3N/K))`.

## 225 -- Set merging
- `cnt_E` must satisfy `n<=cnt_E<=2.2e6`.  Each merge must use ids at most the
  current `cnt` and satisfy `max(S_u) < min(S_v)`.  The final `q` ids must be in
  range and name exactly the required range-sets.
- Set equality is checked with set size, minimum, maximum, and two independent
  64-bit XOR fingerprints (fixed splitmix64 seeds).  With the merge condition
  the merged sets are disjoint, so XOR/size composition is exact up to a
  negligible 128-bit collision probability.  The expected range fingerprint is
  compared using prefix XORs.
- Extra tokens invalidate.  Output larger than 64 MB is invalid.
- Score: `x=cnt_E`; `P_low=100*(1-x/2200000)`; if `P_low<=60` use
  `max(0,P_low)`, otherwise `min(100,60+ln(880000/x))`.

## 23 -- A=B
- The test strings are regenerated deterministically from `Tid`.  `f=Tid%100`
  selects the family and `Tid/100` seeds a splitmix64 generator:
  - `f=1`: four hand-picked pairs (2 answer 1);
  - `f=2`: 100 random pairs, `|s|=10`, `t` a mutated slice, tuned to about 55%
    answer 1;
  - `f=3`: 100 suffix pairs; `f=4`: 100 prefix pairs (about 55-60% answer 1,
    with longer mutated cases also present);
  - `f=5`: the periodic near misses `c^99a` vs `c^9b` / `c^9a` (1 of 2 answer 1);
  - `f=6`: `c^599a` vs `c^99b` plus a random 500-letter `s` and its 250-letter
    middle slice (1 of 2 answer 1);
  - `f=7..16`: ten consecutive blocks of all ordered pairs of strings over
    `{a,b,c}` of lengths 1..6 (1,192,464 pairs total, ~119,246 per block).
  Because the input directory did not contain the original generator, this is a
  faithful reconstruction of the described distribution, not a byte-identical
  copy of the original strings.
- Program parsing is strict per the owner's answer: one instruction per line,
  no blank lines, no spaces, CRLF tolerated, exactly one `=`, `string1` and
  `string2` length <= 3, at most 1000 instructions, only `(return)` may contain
  parentheses.  A single terminating newline is tolerated.
- The A=B machine is simulated literally: first executable line, leftmost
  replacement, return replaces the whole string and stops.  Execution limit is
  `2*max(2L^2,50)` and string length limit `2*(2L+10)`.
- Any incorrect string, execution overflow, or length overflow makes the whole
  file 0 (owner's rule).  Otherwise scores are averaged over all generated
  strings.  Per-string score uses `C=max(2L^2,50)`, `E=executions`:
  `E=0 -> 100`; else `Lc=60*max(0,(2C-E)/C)`; `P=Lc` if `Lc<=60`, else
  `min(100,60+ln(C/E))`.

## 6 -- World Map
- All provided test files have `T=1`; the checker supports the same sequential
  format for larger `T` and averages the per-scenario scores.  The scenario
  count is never expected in the output.
- After `K` the output must contain exactly `K` row-length values, each equal
  to `K`, followed by `K*K` color values.  (`K` followed directly by the grid
  is rejected, per the owner's answer.)  `1<=K<=240`.
- Validation: every color 1..N appears; every input edge occurs as a pair of
  side-adjacent cells; every side-adjacent pair of differently colored cells is
  an input edge.  Equal-color adjacency is unrestricted.
- Extra tokens invalidate.  Score uses `L=60*max(0,(6-K/N)/4.5)`;
  `P=L` if `<=60`, else `min(100,60+ln(1.5N/K))`.

## Known approximations
- Problem 112: reference values are an interpolation of the two anchors because
  no stored references were present.
- Problem 23: the exact original string generator was not present; the
  reconstruction follows the owner's described families/statistics.
- Problem 145: the loop solver has a 7 s fallback that treats a hard timeout as
  `c>=6` (low score rather than a hang).
- Problem 11: feasibility of `-1` is assumed to be equivalent to full
  connectivity from the start.
