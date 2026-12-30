# Checker decisions and limitations

All ten problems have a C++17 checker at `checkers/<id>/check.cpp`, with the
headers needed to compile it in the same directory. Invocation is exactly:

```
g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp -o /tmp/check
/tmp/check input.in contestant.out reference.ref
```

Ordinary invocations print `POINTS <number>` as their final stdout line, on the
**0–100** scale required by this environment. References in some statements to
reporting a ratio or `P/100` do not change that interface.

## Material limitations

| Problem | Status |
| --- | --- |
| 6, 11, 15, 22, 210, 213, 225 | Implemented; no external reference data needed. |
| 112 | Checker implemented, but **the supplied directory contains no stored reference outputs/distances**. The 20 exact required values were requested and have not been supplied. No approximate or fabricated `.ref` files are delivered. This checker intentionally reports a grader failure until the required reference file is supplied. |
| 23 | Interpreter implemented and differentially tested. **The generator is a reconstruction**, because the supplied material does not specify the RNG, exact hand-picked pairs, random sampling procedure, or exhaustive ordering/boundaries. Those details were requested and have not been supplied. The precise reconstruction below is deterministic but cannot be claimed to reproduce the unavailable original generator. |
| 145 | Exact solution counting when the search finishes. A deliberately bounded solver returns a conservative zero if its CPU/storage budget is exhausted. This may under-score an exceptionally difficult valid puzzle. |

Problem 23 also has an 8-second CPU guard and may conservatively score zero if
simulation exceeds it. These limitations are explicit; neither incomplete loop
enumeration nor partially tested A=B programs receive a guessed positive score.

## Common parsing, resource, and reference policy

* For **6, 15, 22, 112, 213, 225**, arbitrary ASCII whitespace separates tokens.
  Any extra non-whitespace token after the complete answer invalidates it.
* Integers are signed decimal tokens with optional `+` or `-`; leading zeros
  are accepted. Parsing checks overflow before arithmetic. Decimal points and
  exponent notation are not accepted for integers. Numeric tokens must end at
  whitespace or EOF, so `1junk` is not interpreted as `1`.
* Floating-point tokens accept ordinary decimal/scientific notation, including
  `.5` and `1.`. NaN, infinities, hexadecimal notation, junk suffixes, and tokens
  longer than 256 bytes are rejected. Computation uses `long double` for sphere
  geometry. Underflow to zero is allowed and is subject to the ordinary checks.
* All output readers stream with bounded buffers. The general file-size limit
  is 128 MiB; problem 210 uses 64 MiB and problem 23 uses 20,000 bytes. An output
  exceeding its limit receives zero for the whole file. This implements the
  owner's permission to choose a policy for excessively large outputs.
* LF and actual CRLF endings are recognized by the line reader. A bare final
  CR without LF is not silently removed. Problem 145 additionally has its
  specifically required stripping rule, which can remove such a CR.
* Line caps are 1,000,002 bytes for problem 11, 1 MiB for problem 145, and 32
  bytes for problem 23; shorter problem-specific semantic limits also apply.
* Malformed contestant output, impossible constructions, and ordinary reader
  errors return zero, without propagating exceptions. Problem 112's reference
  failure is the explicit exception described below.
* All scores use the statements' natural logarithm with coefficient **one**,
  not an older scoring curve. Zero-objective exceptions are applied only after
  feasibility checks. Scores are clamped to [0,100] and printed with 12 decimal
  places. The environment averages scores across files.
* Only problem 112 reads its reference argument. All other physical references
  are computed from input and fixed constants, as required by owner answer 15.
* `checkers/common.hpp` is the canonical shared source; identical local copies
  make each problem directory independently compilable.

## 6 — World Map

* Input begins with the sample-grader scenario count `T`. Each scenario consumes
  a map from the same output stream. No scenario count is allowed in the output.
  All supplied files have `T=1`. If a future input has multiple scenarios, all
  must be valid and their points are averaged within the file.
* Output is `K`, then exactly `K` row lengths, all equal to `K`, then the `K*K`
  country labels. This follows owner answer 10; the row-length list is mandatory
  and the sample's blank line is not mandatory.
* Require `1 <= K <= 240`, labels in `1..N`, every country present, every listed
  country adjacency realized by a shared cell side, and no unlisted adjacency.
  A country's cells need not be connected. Diagonal contact has no effect.
* Use `a=1.5*N`, `L=60*max(0,(6-K/N)/4.5)`; retain `L` when at most 60,
  otherwise award `min(100,60+ln(a/K))`. `K=0` is infeasible regardless of the
  scoring formula's generic zero-objective clause.

## 11 — Palindrome Path

* The first physical line is the entire sequence. Empty first lines are allowed;
  a completely absent first line is rejected. Subsequent lines must be empty.
  CRLF and trailing empty lines are accepted. Spaces on the first line remain
  part of the sequence; spaces on subsequent lines are not empty lines.
* Enforce length at most 1,000,000 and a byte-for-byte palindrome. Only uppercase
  `L`, `R`, `U`, `D` move. Every other byte is a no-op that still counts toward
  length and palindrome symmetry, as required by owner answer 13. Thus symmetric
  no-op spaces can be valid even though a normal trailing space breaks symmetry.
* Start is visited initially. Blocked/out-of-bounds moves stay in place. Every
  blank cell must be visited and the final position must equal the exit.
* Exact `-1` is accepted with 100 points precisely when some blank cell is
  disconnected from the start. The supplied connected instances were separately
  verified to admit valid palindrome walks under the length cap: the validation
  constructor builds a synchronizing word, a traversal, and its mirrored prefix.
  Thus the connectivity criterion suffices for all supplied tests.
* For a feasible walk, `B=12*b*max(n,m)` with `b` the number of blank cells.
  Empty walks receive 100; otherwise use `L=60*max(0,2-length/B)` and the
  minimizing logarithmic continuation with reference `B`.

## 15 — Prefix/suffix swaps

* Read `m` and exactly `m` pairs, with `0 <= m <= 4*n`. Each pair must have
  positive lengths and `x+y<n`. Simulate `[A|B|C] -> [C|B|A]` exactly.
* For `n>=4`, require the sorted permutation. For `n=3`, the only legal
  operation exchanges the two endpoints: the target is the lexicographically
  smaller of the input and its endpoint swap. Requiring sorted order in this
  special case would wrongly reject valid optima.
* Score with `a=2*n+1` and `L=60*max(0,(4*n-m)/(2*n-1))`, including 100 for a
  feasible zero-operation answer.

## 22 — Tree decomposition

* Reconstruct the original tree from the parents. Its degree-one vertices,
  sorted by label, form the additional cyclic ring roads. Road multiplicity
  does not affect edge coverage.
* Require `1 <= K <= 4*N`. A declared bag length may be zero and may exceed
  four when entries repeat. Deduplicate entries; reject only out-of-range
  members or more than four **distinct** members, per owner answer 14.
* The following `K-1` edges must form a tree. Self-loops, duplicate edges,
  cycles, and out-of-range endpoints fail.
* Check every original/ring road is covered by at least one bag, and every
  intersection occurs. For each intersection, count its occurrences and the
  decomposition edges whose two bags both contain it. On a tree, its induced
  subgraph is connected exactly when that edge count is occurrences minus one.
  This is an exact running-intersection check, not a sample or hash check.
* Score with `a=3*N`, `L=60*max(0,(5*N-K)/(2*N))`, and the minimizing continuation.

## 23 — A=B

### Program and execution semantics

* Every physical line must be an instruction. Blank lines, spaces, and extra
  empty lines at EOF are invalid. A single terminating LF/CRLF is allowed, as
  is EOF immediately after the final instruction. At most 1,000 instructions.
* There must be exactly one `=`. Left and right strings have length at most
  three and contain only ASCII letters/digits. An optional exact `(return)`
  prefix after `=` marks a return and is excluded from the right-string length.
  Empty left and/or right strings are permitted. Other parentheses are invalid.
* Each execution chooses the earliest matching instruction and its leftmost
  occurrence. An empty left string matches position zero. A return replaces
  the entire current string and halts, counting as one execution. No matching
  instruction halts without counting an execution.
* With initial length `L`, enforce at most `2*C` executions, where
  `C=max(2*L*L,50)`, and current length at most `4*L+20`. Halt after exactly
  `2*C` executions is allowed. An immediately self-replacing non-return rule
  is rejected early because it necessarily loops forever.
* Match availability is maintained incrementally for patterns of lengths 1–3.
  Duplicate left sides are handled by the earliest rule, which always dominates
  later rules with the same left side. The chosen replacement position is still
  the actual leftmost occurrence in the current string.
* The final string must be exactly `0` or `1`, matching the actual substring
  predicate. One failure makes the entire file zero. Only when every generated
  string passes are per-string scores averaged. Each score uses `a=C`,
  `Lscore=60*max(0,(2*C-E)/C)` and the minimizing continuation.

### Deterministic generator reconstruction — imperfect

The owner described the families but did not supply enough information to
recover their exact contents. The implementation uses `Tid%100` for the family,
`Tid/100` to seed **C++ `std::mt19937`**, and `rng()%bound` for bounded sampling.
There is no dependency on library-specific `uniform_int_distribution` behavior.

1. Pairs `("a","a")`, `("a","b")`, `("abc","bc")`, `("ab","abc")`.
2. 100 random length-10 strings. Choose a uniform start in 0–9 and a uniform
   positive slice length within the remaining suffix. With probability 6/10,
   mutate one uniform slice position to one of the other two letters.
3. 100 pairs of suffixes, with independently sampled lengths 1–10, of a fresh
   random length-10 string per pair.
4. The same as family 3, using prefixes.
5. `c^99a` against `c^9b`, then `c^99a` against `c^9a`.
6. `c^599a` against `c^99b`, then a random length-500 string against its length-250
   slice starting at zero-based position 125.
7. Families 7–16 partition all ordered pairs of the 1,092 nonempty `a/b/c`
   strings of lengths 1–6. Strings are ordered first by length, then
   lexicographically; the first string is the outer pair index. There are
   1,192,464 pairs. Block `b` uses indices `[floor(total*b/10),
   floor(total*(b+1)/10))`, for `b=0..9`.

These choices match the described family shapes, but random draws, four
hand-picked pairs, and ordering/boundaries remain unverified. The owner's
mention of a length-101 string does not identify its pair, and it cannot be
recovered from the integer Tid alone. Unsupported family numbers cause a
grader error; all supplied Tids use families 1–16.

The simulation checks its CPU budget every 65,536 executed instructions and
returns zero with a stderr diagnostic after eight CPU seconds. This preserves
the checker-call resource limit but is a possible conservative under-score.

## 112 — SphereSpread

* **Missing grading data:** no reference outputs or distance files exist in the
  supplied read-only input tree. The owner's approximate endpoints do not
  determine the twenty exact numbers. No alternative placement or interpolated
  value is substituted. See `checkers/112/ref/README.md` for the required files.
* Read the **first** reference token as `R`; later reference tokens are ignored.
  Missing, malformed, non-finite, or non-positive `R` is a grader error:
  stderr explains the issue, process exit status is 2, and no `POINTS` line is
  emitted. This deliberately distinguishes broken grader data from contestant
  zero, following owner answer 15.
* Output has one nonnegative finite claimed distance and exactly `n` triples.
  Duplicate points are allowed, but then the actual minimum is zero.
* The sphere inequality is checked on its stated squared norm `s=x²+y²+z²`:
  accept `s <= 1 + 1e-9*max(1,s)`. This explicitly chooses the squared-norm
  interpretation of the statement's absolute-or-relative boundary tolerance.
* Recompute every pairwise Euclidean distance. Accept the claim `X` if
  `abs(X-actual) <= 1e-6*max(1,abs(X),abs(actual))`.
* Per owner answer 16, the **claimed** `X` drives scoring after that check.
  Use `60*X/R` up to 60 points; above that, `min(100,60+ln(X/R))`. Zero earns zero.

## 145 — Number Loop Construction

* Read exactly twelve puzzle rows. For each row, strip from its two ends only
  characters **other than** spaces and digits `0..3`, then require exactly
  twelve characters. Never strip significant spaces and never pad a short row.
  This follows the owner's specific rule, including accepting wrappers such as
  `|...|` when they are stripped from the ends. Internal extraneous characters
  remain invalid. Empty lines after row twelve are allowed.
* Require the template's blanks exactly; every other cell has a permitted
  digit. Mode 0 permits 0–3, mode 1 permits 1–3. There are 56 clue cells.
* Encode all 312 edges, vertex degree in `{0,2}`, each clue's exact boundary
  count, and at least one selected edge. A local incremental CDCL SAT solver
  finds models. Their selected components are closed simple cycles.
* A cycle is counted only if **by itself** it satisfies every clue. Then exclude
  that cycle's complete edge set. An invalid cycle is excluded as well: a valid
  single-loop solution cannot contain a closed cycle as a proper subset. This
  enumerates distinct single loops exactly and stops after six. Disconnected
  collections of loops are never counted as a solution.
* Let `u=ones/56`. Use the stated buckets: zero solutions gives 0; six or more
  gives `1+9u`; counts five through two give `10+10u`, `20+10u`, `30+10u`,
  `40+10u`. For one solution, use `L=50+50u`, `E=56-ones`, `a=44.8`; `E=0`
  gives 100, `L<=60` retains L, otherwise `min(100,60+ln(44.8/E))`.
* Search has an eight-second CPU guard, at most 500,000 clauses, and at most
  8,000,000 stored literals. Exhaustion returns zero with a stderr diagnostic,
  rather than pretending that the partial solution count is complete. The
  clause limits also keep memory below the checker's 256 MiB budget.

## 210 — Fighter Scheduling

* Commands are line-oriented with ASCII whitespace between tokens. Recognized
  commands require exact arity and signed 64-bit decimal integers. Unknown,
  malformed, and infeasible action lines are ignored, not file-invalidating.
  Tokens longer than 1,024 bytes are treated as malformed; arbitrary amounts
  of inter-token or surrounding whitespace are streamed without allocation.
* Commands execute immediately in printed order. Fighters start with zero fuel
  and missiles. Each fighter may make at most one **successful** move per frame;
  failed moves do not consume that allowance. Collisions between fighters are
  not forbidden by the statement and impose no additional restriction.
* Refuel/reload requires being on a blue base at that moment, including after
  moving there in the same frame. Positive requests must fit both supply and
  remaining capacity in full; nothing is clamped. Non-positive requests do
  nothing. Supplies and fighter inventories update immediately.
* An attack must target an adjacent live red base with a positive missile count
  no greater than inventory. It consumes the entire requested count, including
  overkill. Damage accumulates; value is added once when positive defense reaches
  zero. Attacks on already destroyed bases consume nothing.
* Defense-zero red bases begin destroyed and can be entered. They never add to
  `V`, even with an attack, but do contribute to `W`, exactly as owner answer 4
  requires. Blue-base defense/value have no combat role.
* A line consisting of token `OK` closes a frame and resets move allowances.
  Read at most 15,000 closed frames. After the 15,000th delimiter, any
  non-whitespace byte invalidates the entire output. An unclosed final frame
  within the limit executes normally; ending early otherwise leaves idle frames.
* Outputs over 64 MiB receive zero for the whole file, not a score based on the
  prefix. Within that cap, every line is processed, including malformed ones.
* Compute `W` from all red-base values and `V` from successful destructions as
  above. If `W=0`, score zero. Otherwise retain `100*V/W` through 60 points and
  use `min(100,60+ln(V/(0.6*W)))` above 60.

## 213 — Sequence Shift

* Require `1 <= x <= n`, `0 <= m <= 230*n`, and exactly `m` triples.
  Indices are one-based inclusive; each interval must have length `x`.
  Direction must be 0 or 1. Simulate exactly one cyclic left or right shift.
* Final sequence must be `1..n`. Length-one shifts are legal no-ops and count
  as operations. Zero operations only earns 100 when already sorted.
* Interpret the scoring section's `T` / “tree operations” as the number `m` of
  printed shifts. Use `a=23*n`, `L=60*max(0,(230*n-m)/(207*n))` and continuation.

## 225 — Ordered Set Merges

* Require `n <= cnt_E <= 2,200,000`, exactly `cnt_E-n` merges, and exactly `q`
  answer IDs. A merge references only previously existing sets, in the printed
  order, and must satisfy `max(left)<min(right)`. Existing sets remain available;
  repeated construction of an identical set is permitted.
* Validation is exact and deterministic without storing large bitsets or using
  probabilistic hashes. Value separation makes the child sets disjoint. Track
  each set's value minimum/maximum, cardinality, and original-position
  minimum/maximum. All values come from the input permutation.
* A requested position interval `[l,r]` equals a constructed set exactly when
  its position minimum is `l`, maximum is `r`, and cardinality is `r-l+1`.
  Distinctness and the bounds then force every position in the interval to be
  present, so this test does not merely compare endpoints.
* `cnt_E` includes initial singletons. Use `L=100*(1-cnt_E/2200000)`, reference
  880,000, and the minimizing continuation. The generic `cnt_E=0` special case
  is unreachable for valid supplied inputs because `n>=1`.

## Validation and reproduction

Run from the working directory:

```
python3 validation/test_checkers.py
python3 validation/official_and_stress.py
g++ -O2 -std=gnu++17 validation/loop_differential.cpp -o /tmp/loop_test
/tmp/loop_test
g++ -O2 -std=gnu++17 validation/ab_differential.cpp -o /tmp/ab_test
/tmp/ab_test
```

* The first suite covers valid/invalid/edge outputs for every checker, every
  supplied input with malformed output, random malformed bytes, score branches,
  the owner's parsing rules, frame semantics, zero-defense bases, overflow,
  non-finite geometry, and explicit reference failures.
* Large-answer tests construct valid outputs for all ten map, permutation, and
  maze inputs; full-size tree-decomposition and ordered-set inputs; and all
  twenty sphere sizes. Sphere tests use temporary independently computed
  reference **fixtures**, which are not shipped as official references.
* Stress tests include 400,000 four-element bags, up to 2.2 million sets, up to
  230,000 length-1,000 shifts, and immediate rejection of 129 MiB sparse outputs.
  Checker subprocesses enforce 10 CPU seconds and 256 MiB address space.
* Loop counting is compared with independent enumeration of every simple cycle
  on 2×2, 3×3, and 4×4 cell grids, across 4,625 clue configurations. The cycle
  counts of those unconstrained grids are 13, 213, and 9,349 respectively.
* Incremental A=B execution is compared with a straightforward interpreter on
  48,000 generated program/string combinations, including 2,116 successful
  executions and many step-limit/growth-limit failures.
* Per-call results and timings are saved in `validation/results.json` and
  `validation/large_results.json`. Validation constructors and their outputs do
  not participate in scoring or replace any required official reference.

Final recorded run: **527 regression calls + 62 large/official calls passed**,
plus **4,625 loop-count and 48,000 A=B differential comparisons**. The slowest
checker invocation in that run took approximately 0.061 seconds wall time on
this machine. These measurements cover the exercised cases, not every possible
adversarial SAT instance or A=B program.
