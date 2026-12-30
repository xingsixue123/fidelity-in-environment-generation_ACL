# Checker decisions and validation

All ten checkers are C++17 and self-contained within their problem directory.
Compile, for example, with:

```sh
g++ -O2 -std=gnu++17 -I checkers/225 checkers/225/check.cpp -o check225
./check225 input.in output.out reference.ref
```

Each executable catches validation failures and prints a final `POINTS` line in
the range 0–100. Scores are printed with twelve decimal places. They are points,
not the 0–1 ratios mentioned in some original statements. The natural logarithm
has coefficient **one**, exactly as specified in these statements.

## Known limitations

* **23 is approximate.** Neither its hidden strings nor the algorithm converting
  `Tid` into strings was supplied. The language interpreter and per-string
  scoring are implemented, but the hidden corpus cannot be uniquely recovered
  from three aggregate grades. The included references use a deterministic,
  weighted substitute corpus calibrated to those grades. Different programs can
  therefore receive different scores from the owner's hidden checker. Matching
  the examples does **not** establish equivalence to that checker.
* **112's references are numerically recovered.** The positive graded examples
  determine each missing reference distance to the precision of the owner's
  six-decimal scores. Their original unrounded values are unavailable. The
  resulting numerical uncertainty is small, but exact unrounded equivalence
  for every future output is not promised.
* **11's impossibility recognition is conservative.** A `-1` certificate is
  accepted when some blank cell is disconnected from the start. This accounts
  for all accepted impossibility examples. No exhaustive search is used to
  establish nonexistence of a length-bounded palindromic walk on a connected
  maze; such a certificate would receive zero.
* **145 has an exponential search in the worst case.** Its solution counts are
  exact when search completes, stopping once six solutions have been proved.
  An internal eight-second CPU / fourteen-second wall guard returns zero if search is incomplete;
  it never substitutes an unproved solution count. Thus a difficult valid
  puzzle can receive zero. A=B execution has the same CPU guard.

## Shared parsing and resource choices

Integer formats are whitespace-delimited, with optional sign and decimal digits
only. Integer overflow, missing fields, out-of-range values, and extra nonwhite
tokens are rejected. Numeric lines need not occur at the exact line breaks in
the statement. Floating values must be finite; `NaN`, infinity, and floating
overflow/underflow reported by `strtold` are rejected. Floating-point syntax is
the C library's syntax, including scientific and hexadecimal notation.

All declared sizes are checked before allocating storage. The common reader is
streaming and bounds token lengths and bytes read; it never reads a whole
untrusted file into memory. Its default scan limit is 128 MiB. A numeric token
is limited to 32 bytes, a real token to 128. This intentionally rejects enormous
whitespace padding and exotic but numerically equivalent oversized tokens.
Smaller statement-derived bounds apply to walks, programs, and puzzle grids.
LF and CRLF line endings are accepted for line-oriented formats.

Problem 210 is the explicit exception to rejection of malformed output: malformed
lines are ignored and the reward from successfully executed actions is retained.
Its handling of exceptionally large output is described below.

Every `common.h` is copied into the corresponding problem directory, so the
checkers do not require headers from another directory. No checker accesses the
supplied examples or original input directory at runtime. Only 23 and 112 need
reference files; all other checkers ignore their third argument.

## 6 — World Map

* Read the leading scenario count. For each scenario require `1 <= K <= 240`,
  then K declared row lengths, all equal to K, and exactly K² colors in `1..N`.
  The blank line in the sample output format has no semantic meaning.
* Every color must occur. Compare the set of horizontal/vertical color contacts
  exactly with the supplied edge set. A country's cells need not be connected;
  diagonal contacts do not count.
* Use `a=1.5*N`, `L=60*max(0,(6-K/N)/4.5)` and the stated logarithmic upper band.
  K=0 is infeasible, so the formal zero-objective exception never applies.
* For multiple scenarios use the arithmetic mean of their scores. Any malformed
  or infeasible scenario rejects the entire file. Official inputs contain one
  scenario each, so the intra-file aggregation choice does not affect them.

## 11 — Palindrome Path

* Read one output line, followed only by whitespace. A line containing exactly
  `-1` is an impossibility claim. Otherwise the line must contain only U, D, L,
  and R and have length at most 1,000,000. Spaces on that line are invalid.
* The empty line is the zero-length walk. A completely empty file is rejected
  because it does not contain the required output line.
* Check palindromicity, simulate blocked/out-of-bounds moves as staying in
  place, count the start as visited, require every blank cell visited, and
  require the final cell to be the exit.
* For `-1`, flood-fill the start component and award 100 iff at least one blank
  cell is unreachable. The limitation for connected instances is stated above.
* A feasible zero-length walk earns 100. Otherwise use
  `B=12*b*max(n,m)`, `L=60*max(0,2-length/B)`, and the stated upper band.

## 15 — Prefix/suffix block exchange

* Enforce `0 <= m <= 4*n`, positive prefix/suffix lengths, and a nonempty middle.
  Apply each operation exactly as `[suffix | middle | prefix]`.
* For n>=4 the target is the sorted permutation. For n=3 the only legal
  operation swaps the endpoints, so the target is the lexicographically lesser
  of the input permutation and its endpoint swap, even if that target is not
  fully sorted. This matters for small inputs beyond the supplied tests.
* Require the target before applying the zero-operation exception. Otherwise
  use `a=2*n+1` and `L=60*max(0,(4*n-m)/(2*n-1))`.

## 22 — A+B Problem / tree decomposition

* Construct all original parent edges and the ring through the original
  degree-one vertices in increasing label order, including the wraparound edge.
* Enforce `1 <= K <= 4*N`. Bags are mathematical sets: duplicate members are
  rejected, cardinalities 0..4 are allowed, and every member must be in `1..N`.
  Empty bags are permitted because the statement gives only an upper bound.
* Check the K−1 output edges with a disjoint-set union structure. Cycles, repeated
  edges, self edges, and invalid endpoints are rejected. K−1 acyclic edges imply
  the new graph is connected.
* Check edge coverage exactly using the sorted pairs co-occurring in bags.
* For each original vertex j, count its bag occurrences and the new-tree edges
  whose two endpoint bags both contain j. Its occurrences form a nonempty
  connected subtree iff `occurrences > 0` and `internal_edges = occurrences-1`.
  This is exact, not a probabilistic connectivity check.
* Use `a=3*N` and `L=60*max(0,(5*N-K)/(2*N))`. No reference is required.

## 23 — A=B

### Language implementation

* Ignore empty lines; other lines must have exactly one `=` and match an ordinary
  replacement or the exact `(return)` form. Only ASCII letters and digits may
  appear in either string, and each string has length at most three. Empty
  strings are legal. Spaces and other uses of parentheses are rejected.
* Permit at most 1,000 nonempty instruction lines; scan at most 32 KiB of output.
* Execute the first applicable instruction and replace its leftmost match.
  Empty left sides match at the beginning. Return instructions count as one
  execution. Halting because no instruction matches does not add an execution.
* Enforce both `2*max(2*l*l,50)` instruction executions and intermediate length
  `4*l+20`. Exactly the execution limit is allowed if the program then terminates
  without executing another instruction. Detect identity replacements as an
  immediate infinite loop. Check the actual returned string against `0` or `1`.
* The interpreter maintains exact ordered occurrences of length-one through
  length-three patterns and updates matches locally after replacement. This
  avoids rescanning every rule and the whole string after every instruction.
* Any failing subcase gives the file zero. Successful subcases use the stated
  `C=max(2*l*l,50)` scoring formula, including executed return instructions.

### Missing corpus and reference construction

`ref/<case>.ref` contains a count followed by `weight s t` rows. The reported
score is their normalized weighted mean. This weighting is an approximation to
the unspecified distribution of generated subcases; it is **not** claimed to be
the owner's actual arithmetic mean over its actual hidden strings.

`validation/prepare_references.py` reproduces these references. The substitute
coverage includes all pairs of ternary strings of lengths one through three
with pattern length no greater than source length, 160 seeded random positive
and negative cases up to length 60, and repeated/periodic cases up to length 64.
Every probe must pass, irrespective of its scoring weight.

Interpreting the first graded program shows that it incorrectly accepts every
pattern longer than its source, but passes the shorter-pattern probes. For
seeds where the owner gave that program zero, longer-pattern probes are also
included. Positive examples necessarily did not exercise that error. For those
seeds, broad probes have 1% of the scoring weight, and the remaining mixture of
two short/long test families is fitted to the owner's score. The resulting
weights are recorded in `validation/ab_calibration.json`.

This design checks arbitrary programs semantically; it contains no output hash,
source comparison, or program-to-score lookup. Nevertheless, the family choice
and weights are inferred from limited evidence and can disagree substantially
with the hidden checker for other programs. Recovering the actual generator
would be necessary to remove this limitation.

## 112 — SphereSpread

* Read one nonnegative claimed distance and exactly n triples of finite
  coordinates. Require squared radius `<= 1+1e-9`, interpreting the tolerance
  against the explicitly stated squared-radius constraint.
* Compute all pairwise squared distances in `long double`. Compare the smallest
  actual distance with the claim using
  `abs(actual-claim) <= 1e-6*max(1,abs(actual),abs(claim))`.
* Score the claimed distance after validation, as specified. Zero distance is
  worth zero, even for a feasible collection of coincident points.
* Each reference file contains R. The positive ex1 grade is in the linear band,
  so recover `R = 60*claimed_distance/owner_points`. All twenty references are
  generated this way. The grader's six-decimal rounding leaves approximately
  1.2e-8 relative uncertainty in R at worst. No geometry solver or optimality
  assumption is needed to recover this normalization.
* Use `L=60*claim/R` below the reference and `60+ln(claim/R)` above it, capped at
  100. The reference preparation script records the reproducible computation.

## 145 — Number Loop Construction

* Require exactly twelve lines of twelve characters, preserving every space in
  the template. LF/CRLF terminators are not grid characters; a final newline is
  optional. An extra thirteenth line, even empty, is rejected.
* Check the input mode and all 56 clue positions. Mode 0 allows 0..3; mode 1
  allows 1..3. No supplied loop is needed; the checker counts puzzle solutions.
* Model all 312 grid edges as Boolean variables. Propagate exact clue totals
  and vertex degree in {0,2}. Branch on remaining edges. A completed cycle
  forbids selected edges outside it and forces all unknown edges off; this
  rules out disconnected loops. The empty edge set is not a solution.
* Count to six, then stop. Each edge assignment is counted once; traversal
  direction and starting vertex do not create different solutions.
* Use the six stated count buckets and `u=number_of_ones/56`. In the unique
  bucket use the exact integer deficit `E=56-number_of_ones`, reference 44.8,
  and the stated lower/upper branches. E=0 gives 100 only after uniqueness has
  been proved.
* The time guard and possible conservative rejection of difficult
  puzzles are described under known limitations.

## 210 — Fighter scheduling

* Process commands sequentially in output order. `OK` ends the current frame;
  an unterminated final frame is executed. Stop after 15,000 frame terminators;
  output after that limit has no effect.
* A fighter may make at most one **successful** move per frame. Invalid attempts
  do not consume fuel or that allowance. Fuel/reloading commands and attacks
  have no additional per-frame count limit. These choices follow the explicit
  per-frame movement limit and unrestricted resupply wording.
* A successful move costs exactly one fuel. Blue bases, neutral cells, and
  destroyed red bases are traversable. Live red bases are not. Fighters do not
  block one another; the statement gives no collision rule.
* Fuel and missile transfers are clamped to the requested nonnegative count,
  remaining supply, and free capacity. An overlarge request is not all-or-nothing.
  Resupply checks the fighter's position at that command's execution time.
* Attacks require a valid adjacent live red base and enough missiles for the
  full nonnegative requested count. Overkill is permitted. Repeated destruction
  cannot earn the base's value twice. Red fuel/missile stocks are not captured.
* A zero-defense base starts live, and is destroyed on an otherwise legal
  attack, including an attack of zero missiles. No-action examples in supplied
  cases with zero-defense bases confirm that their values are not awarded at
  initialization.
* Unknown, malformed, infeasible, or extra-token commands are ignored. Command
  names and `OK` are case-sensitive; surrounding whitespace is permitted.
  Lines longer than 4096 bytes are skipped. After scanning 128 MiB or using
  eight seconds of simulation CPU time or fourteen seconds wall time, stop reading and retain the already
  earned reward. These bounds make adversarial unbounded command streams
  terminate; meaningful commands after those bounds are ignored.
* Use V from destroyed bases and W from all red base values. W=0 earns zero.
  Use `100*V/W` through 60 points, then `60+ln(V/(0.6*W))`.

## 213 — Sequence Shift

* Require `1 <= x <= n`, `0 <= m <= 230*n`, valid intervals of exactly x elements,
  and direction exactly 0 or 1. A length-one shift is legal and still counts as
  an operation.
* Simulate every single-element rotation and require the final identity
  permutation. A valid zero-operation output earns 100; otherwise use
  `a=23*n`, `L=60*max(0,(230*n-m)/(207*n))` and the upper band.
* The Scoring section's phrase “tree operations” is interpreted as the m
  sequence-shift operations in this problem, not an implementation's internal
  data-structure operations.

## 225 — Ordered set unions

* Require `n <= cnt_E <= 2200000`. Every merge must reference two earlier nodes
  and satisfy the strict condition `max(left_values) < min(right_values)`.
  Nodes are persistent; merging does not delete them. Unused nodes are legal
  and still count toward the objective.
* Track value extrema, original-position extrema, and cardinality for each set.
  Strict value separation proves the operands disjoint, so cardinalities add
  exactly. Because the input is a permutation, a set equals a query range iff
  its minimum/maximum original positions equal the query endpoints and its
  cardinality equals the range length. This is a deterministic exact check;
  no hash or large per-node bitset is used.
* Verify all q referenced answers, allowing repeated query IDs. Score total
  nodes including initial singleton nodes, with reference 880000 and
  `L=100*(1-cnt_E/2200000)`. Since n>=1, zero total nodes is infeasible.

## Validation

`validation/regression.py` compiles all ten sources with the specified flags and
compares each supplied finished output with its owner grade at tolerance 1e-6.
The one missing contestant output (problem 11, ex3, case 2, TLE) is excluded.

| Problem | Available graded outputs matched |
| --- | ---: |
| 6 | 30/30 |
| 11 | 29/29 |
| 15 | 30/30 |
| 22 | 30/30 |
| 23 | 48/48 |
| 112 | 60/60 |
| 145 | 6/6 |
| 210 | 30/30 |
| 213 | 9/9 |
| 225 | 60/60 |
| **Total** | **332/332** |

`validation/selftest.py` passed 118 checks covering valid constructions, malformed outputs, empty
outputs, oversized tokens, negative/overflowing bounds, nonfinite coordinates,
extra fields, score branches, simulator edge cases, and resource-limit checks.
It runs each checker with 10 seconds CPU and 256 MiB address space limits.

`validation/resource_test.py` passed 12 further checks under those same limits:
a 1 GiB sparse malformed output for each checker, 256 MiB of ignored simulator
lines following a successful attack, and a large valid set-union output. The
simulator test verifies that a resource cutoff preserves previously earned
reward. Its report is `validation/resource_results.json`.

`validation/internal_test.cpp` independently compares the incremental A=B
interpreter with a simple string-based interpreter on 15,000 randomized runs.
It also compares the loop counter with exhaustive enumeration of all edge
subsets on a restricted 2×2 board for 1,000 clue configurations. Both comparisons
passed. These checks exercise implementations beyond the graded examples;
they cannot validate the unavailable A=B generator.

Machine-readable reports are in `validation/owner_results.json` and
`validation/selftest_results.json`. Reference preparation, compilation, and
validation used only local supplied files and the local compiler/Python.
