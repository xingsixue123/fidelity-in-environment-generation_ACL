# Checker decisions

All ten problems have C++17 checkers. Each `checkers/<id>/` directory contains
`check.cpp` and its required headers. Compile from this working directory, for
example:

```sh
g++ -O2 -std=gnu++17 -I checkers/145 checkers/145/check.cpp -o /tmp/check145
/tmp/check145 input.in contestant.out /dev/null
```

Problems **23 and 112 require the supplied per-case `.ref` files**. The other
eight checkers ignore the reference argument. No external libraries, services,
downloads, or executables are needed at grading time.

## Shared conventions

- The final stdout line is `POINTS x`, on the requested **0–100** scale. Some
  statements mention a ratio or reporting `P/100`; that concerns their former
  checker interface. Here the adapter reports `P`, as the task explicitly asks.
- Every logarithmic upper branch uses the natural logarithm with coefficient
  **one**, with no rescaling of the logarithmic improvement. The lower branch
  is retained at equality with 60. Scores are clamped to [0,100] and printed
  with twelve decimal places. Hard feasibility constraints precede scoring.
- Invalid constructions receive zero. Problem 210 is the stated exception:
  malformed or infeasible action lines are ignored while successful actions
  retain their effects.
- Integer-based constructions use whitespace-separated tokens; line wrapping
  is immaterial. All required tokens must exist and extra non-whitespace data
  is rejected. Signed decimal integers, including a leading `+` and leading
  zeros, are accepted if they fit signed 64-bit arithmetic and the field range.
  Integer tokens longer than 64 bytes are rejected. Floating-point tokens are
  ordinary decimal/scientific notation of at most 128 bytes; hex floats, NaN,
  infinity, and trailing junk are rejected.
- Line-based formats (11, 23, 145, 210) have the rules described below. LF and
  CRLF are supported. A nonempty last line may omit its final newline.
- For resource safety, token-based construction files are capped at 128 MiB,
  with bounded, buffered parsing instead of loading the file into memory.
  This is far larger than ordinary valid outputs, but excessive padding or
  numeric spellings can cause rejection. Problem 11 has a 1,000,004-byte cap,
  problem 23 a 20,000-byte cap, and problem 145 a 170-byte cap, sufficient for
  their full legal formats including CRLF. Problem 210 has a different,
  prefix-processing policy below. Allocation/parsing exceptions produce zero.

## 6 — World Map

The sample-grader format is authoritative: for each input scenario, read `P`,
then all `P` row lengths `Q`, then the cells. The blank line in the sample
format is optional whitespace. Require `1 <= P <= 240`, every `Q[i] == P`, and
every cell in [1,N]. Check that every country occurs, every required adjacency
occurs, and every adjacency between unequal colors is allowed. Country regions
may be disconnected; no connectivity condition is added.

Set `x=P`, `a=1.5*N`, and `L=60*max(0,(6-P/N)/4.5)`. Apply the stated branches.
All supplied files contain one scenario. For completeness, multiple scenarios
are averaged within a file, but any invalid scenario makes the file invalid.
`P=0` remains invalid despite the generic zero-objective scoring clause.
No reference data is needed.

## 11 — Palindrome Path

Read exactly one line. It must be `-1`, or at most 1,000,000 characters from
`LRUD`. Spaces, additional lines, and an entirely absent output line are
invalid. An explicit empty line is the valid representation of an empty walk.
Check the palindrome literally and simulate every attempted move; a blocked
or out-of-bounds attempt leaves the position unchanged. The start counts as
visited. Require all blank cells visited and the final position equal to the
exit.

Accept `-1` exactly when a flood fill from the start cannot reach every blank
cell. This decision is verified on the entire supplied dataset: cases 7, 9,
and 10 are disconnected; `validation/solver11.cpp` constructed valid covering
palindromes below the move limit for every other case. It builds a reset word,
appends a covering walk and a route to the exit, and outputs its reversal
followed by the word. Thus no supplied connected case is impossible.

A correct impossibility answer earns 100. Otherwise `B=12*b*max(n,m)`;
score the actual string length with `a=B`, `L=60*max(0,2-x/B)`. A valid empty
walk earns 100. No reference data is needed.

## 15 — Prefix/suffix exchange

Read `m` and exactly `m` pairs. Require `0 <= m <= 4*n` and positive `x,y`
with `x+y<n`. Simulate `[prefix,middle,suffix] -> [suffix,middle,prefix]`.

For `n>=4`, the target is the identity permutation, which is attainable within
the allowed construction bound. For `n=3`, the only legal operation exchanges
the two ends: the target is the lexicographically smaller of the input and
that exchange. The checker does not demand the identity when it is unreachable.
It also does not demand a minimum-operation construction; operation count is
the scored objective.

Use `a=2*n+1`, `L=60*(4*n-m)/(2*n-1)`, and the specified branches. Zero
operations earn 100 only when the input already equals its reachable target.
No reference data is needed.

## 22 — A+B Problem

Reconstruct the input tree and its leaf cycle, using all degree-one vertices
in increasing numerical order, including the closing last-to-first road.
Parallel occurrences of the same road require the same coverage condition.

Require `1 <= K <= 4*N`, and bags of size 0 through 4 with distinct members
in [1,N]. Empty sets are permitted because the statement supplies no positive
lower bound for their size. Reject repeated elements instead of silently
deduplicating an invalid set representation. The `K-1` reported edges must
form a tree; self-loops, repeated edges, cycles, and disconnected constructions
are rejected.

Every original vertex must appear, and every road must have its endpoints in
a common bag. For a vertex occurring in `c` bags, exactly `c-1` tree edges
must join two bags containing it. The induced subgraph is a forest, so this
is an exact connectivity test. Coverage uses sorted integer edge keys;
neither check is probabilistic.

Use `x=K`, `a=3*N`, `L=60*(5*N-K)/(2*N)`. No reference data is needed.

## 23 — A=B

**Missing specification:** the statement provides a seed but no algorithm
for generating the internal test strings. The original hidden set cannot be
recovered from the supplied files. This delivery defines a deterministic
replacement and freezes it in each `ref/<case>.ref`.

Each file contains 205 subcases: all 144 combinations where both `s` and `t`
have length one or two; 48 seeded small random/positive/repetitive cases;
12 longer repetitive, periodic, and negative cases; and one length-1000 case.
The latter varies among a near match, a periodic positive match, a long suffix
match, and independent random strings. Seeds use the explicitly implemented
SplitMix64 generator in `validation/generate_refs.py`, with modulo selection.
The reference format is a count followed by that many `sSt` strings. Expected
answers are recomputed with exact substring search, not trusted from an answer
file. Generation is reproducible using Python's standard library.

Read 1–1000 instruction lines; blank lines and spaces are rejected. Each line
has exactly one `=`. The left and right strings may be empty and contain only
ASCII letters/digits, with lengths at most three. The only parentheses allowed
are the exact `(return)` marker immediately after `=`. This marker is excluded
from the right-string length.

Execute the first applicable rule, replacing its leftmost occurrence. An empty
left side matches at position zero. Count successful executions, including a
return, but not failed pattern searches or the final no-rule halt. Check the
`2*C` execution bound and `4*l+20` current-string bound. The engine maintains
short-pattern occurrences incrementally; repeated complete states can be
rejected as nontermination. Rule priority and leftmost semantics are exact.
An 8-second cumulative CPU guard also returns a diagnostic and conservative
zero if an adversarial program makes maintenance of the occurrence index too
expensive. This is a potential under-scoring limitation for unusually costly
valid programs, beyond the statement's instruction-count bound; none of the
validation programs reached it.

Every subcase must return exactly `0` or `1` as appropriate; any wrong answer
or resource violation makes the entire file score zero. Otherwise compute
`C=max(2*l*l,50)`, score `E` with `a=C`, `L=60*max(0,2-E/C)`, and average the
205 subcase scores. Cross-file averaging is left to the environment.

## 112 — SphereSpread

**Reference choice:** the statement does not supply `R`. Use the minimum
distance of an explicit face-centered cubic lattice packing inside the unit
ball. Enumerate integer triples with even coordinate sum, sort by squared
norm then lexicographically, keep the nearest `n`, and divide coordinates by
the largest retained norm. Their minimum distance is `sqrt(2)/radius`.
All supplied `n` are large enough that the nearest-neighbor pair occurs.
This is an attainable benchmark, not a claim of optimal packing.

Each `.ref` contains the positive distance `R`. The generator also writes
the corresponding coordinate witnesses under `validation/witnesses/112/`.
All twenty witnesses have been checked and earn 60 points.

Read a nonnegative finite claimed distance `X` and exactly `n` triples.
Use long-double arithmetic. Interpret the stated sphere tolerance on the
explicit squared-norm constraint: require `x*x+y*y+z*z <= 1+1e-9`.
Compute all pair distances exactly by enumeration, and require
`abs(X-actual) <= 1e-6*max(1,abs(X),abs(actual))`, the usual combined absolute
or relative tolerance. Equality is accepted; no additional tolerance is added.

The scoring section explicitly names the **submitted** distance as its
objective, so score the verified `X`: `60*X/R` up to 60, then
`min(100,60+ln(X/R))`. Coincident points with a zero claim earn zero, and a
tolerance-sized positive claim is treated according to that same stated rule.

## 145 — Number Loop Construction

Require exactly twelve lines of twelve characters, preserving every blank
including trailing spaces. Exactly the 56 template clue positions hold digits;
mode 0 allows 0–3, mode 1 allows 1–3. Additional lines are invalid.

The counter models all 312 grid edges. Boolean constraints enforce the clue
sums and vertex degrees in {0,2}; a nonempty-edge clause excludes the empty
drawing. A local watched-literal CDCL solver finds candidate edge sets.
Each connected component is a cycle. Test each such cycle by itself against
all clues: if valid, count it once; then forbid its complete edge set.
This cut is exact because a single connected loop containing an entire cycle
must be that cycle. A cycle failing the clues cannot belong to any valid
single-loop solution. Continue until unsatisfiable or six solutions have been
counted. Orientations and starting points are not distinct solutions.

Use the exact bucket table with `u=ones/56`. For a unique solution,
`E=56-ones`, `a=44.8`, and `L=50+50*u`; apply the unique-bucket continuation
including 100 for `E=0`. All other buckets retain their prescribed linear
awards. No reference solution or precomputed answer is used.

**Potentially imperfect on hard submitted puzzles:** exact enumeration is
exponential in general. To return safely inside the external limits, the
solver stops after approximately 8 CPU seconds, 200,000 clauses, or 5,000,000
stored literals. If a guard is reached before classification, the checker
prints a diagnostic to stderr and conservatively awards zero. It never labels
an unfinished search as unique or as having six solutions. This can under-score
a valid hard puzzle. No guard was reached in the supplied-output tests, the
80 planted-loop puzzles, or the exhaustive small-board comparisons.

## 210 — Fighter scheduling

Commands execute immediately in output order. `OK` advances the frame.
At most one **successful** move per fighter per frame is allowed; failed moves
do not consume fuel or that allowance. No extra per-frame attack limit is
invented, and attacks, loading, and movement may occur in the same frame.
Fighters can share a cell; there is no collision rule in the statement.

For fuel/missile loading, a nonnegative request transfers the minimum of the
request, remaining supply, and spare fighter capacity. An attack consumes
exactly the requested nonnegative missile count; insufficient ammunition
invalidates the entire attack rather than clipping it. Overkill is allowed.
Negative counts, nonexistent IDs, bad directions, wrong arity, and unknown
commands are ignored. Zero requests are legal no-ops when their other
preconditions hold. Shared base supplies are updated after each command.

Zero-defense red bases are destroyed initially: cumulative received missiles
start at zero, already meeting their defense. Their value counts once at
initialization, and their cells are traversable. Otherwise a base's value is
added once when its cumulative damage first reaches defense. Red supplies
are never transferred to blue fighters. Blue bases are permanent.

A final frame need not end with `OK`; its commands already executed. EOF
leaves later frames idle. Stop after 15,000 `OK` lines and ignore later output.
Leading/trailing ASCII whitespace on a command line is accepted. Numeric
arguments must fit signed 64-bit integers. Lines longer than 256 bytes are
ignored in full. To bound adversarial output processing, examine at most
128 MiB, retaining rewards from complete processed commands; the remainder
is idle. A command truncated at that byte limit is ignored. These byte/line
caps are implementation limits beyond the otherwise unspecified output size.

Compute `W` from all red-base values and `V` from destroyed bases. If `W=0`,
award zero. Otherwise retain `100*V/W` when at most 60 and use
`min(100,60+ln(V/(0.6*W)))` above it. No reference data is needed.

## 213 — Sequence Shift

Require `1 <= x <= n`, `0 <= m <= 230*n`, and exactly `m` operations. Each
interval must be in bounds, have length `x`, and use direction 0 or 1.
Simulate one-place rotations and require the identity permutation afterward.
Length-one segments are permitted; their operations are counted even though
they do not change the sequence. The scoring text's “tree operations T” is
interpreted as the reported number of sequence operations `m`.

Use `a=23*n`, `L=60*(230*n-m)/(207*n)`. A valid zero-operation answer earns
100, including `n=1`. No reference data is needed.

## 225 — Ordered set unions

Require `n <= cnt_E <= 2200000`, then exactly `cnt_E-n` merge pairs and `q`
answer IDs. Children must already exist, and `max(left)<min(right)` is strict.
Old sets remain available; identical constructions and unused sets are legal
and still contribute to `cnt_E`.

Exact verification uses five small integers per set: minimum and maximum
value, minimum and maximum original position, and cardinality. The ordered
merge condition inductively guarantees disjoint children, so cardinalities
add exactly. A query `[l,r]` is satisfied iff the set has positional extrema
`l,r` and cardinality `r-l+1`. All its distinct positions then occupy the
entire interval, proving exact equality without bitsets or random hashes.
This also prevents adversarially deep merge DAGs from causing recursion or
repeated expansion.

Use the total count, including initial singletons, with `a=880000` and
`L=100*(1-cnt_E/2200000)`. The nominal zero-count exception is unreachable
for a valid supplied input. No reference data is needed.

## Validation and known limits

`validation/test_checkers.py` contains direct valid/invalid/edge tests, 3,000
SAT comparisons against exhaustive truth assignments, 2,500 interpreter
comparisons against a simple string implementation, and all 625 partial
0–3 clue assignments on a 2×2 board compared against exhaustive edge subsets.
It also checks malformed bytes, overflow tokens, missing data, and exact
60-point boundaries. Results are recorded in `validation/unit_results.json`.

All 111 official input files were exercised with supplied solver outputs or
explicit generated witnesses; see `validation/official_results.json`.
Some supplied solvers are incomplete or exceed construction/solver limits:
their outputs are not treated as an acceptance oracle. In particular, the
provided palindrome solver is a placeholder on most connected grids, so the
independent constructive solver was used instead. Solver timeouts recorded for
210 are **contestant-solver** timeouts, not checker timeouts. Partial command
output was still simulated as required.

Additional results are in `validation/resource_results.json` and
`validation/loop_stress_results.json`. Maximum-count set construction used
about 25 MB peak RSS; the long-running rewrite stress case completed in under
one second on this machine. A 1 GiB sparse construction output was rejected
without reading it. The 80 puzzles built from known loops all scored positively.
There were no checker crashes or external timeouts in these tests.

The explicit remaining limitations are the unrecoverable original generator
and conservative execution guard for **23**, the chosen attainable benchmark
for **112**, the conservative search guard for **145**, and the documented
output-processing caps (especially **210**). All ten checkers are implemented;
none is a constant-score placeholder.
