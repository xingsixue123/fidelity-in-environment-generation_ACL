# Checker decisions and verification

All ten problems have C++17 checkers. Each `checkers/<id>/` is self-contained,
including its own copy of `common.h`. Compile with the command in the task.
The canonical shared header is `checkers/common.h`; `tools/build.py` copies it
into each directory before building. No external libraries, downloads, or
contestant executables are used by a checker.

Every checker prints `POINTS x` on a 0–100 scale. Statements mentioning a ratio
channel or `P/100` are adapted to the requested `POINTS` interface: we print P,
not P/100. All logarithms are natural, with coefficient **one**. Feasibility is
checked before applying any zero-objective exception. None of the task formulas
is replaced by a conventional 60-to-100 rescaling.

## Common parsing and resource policy

* Integer-based formats accept ASCII whitespace between tokens, optional signs,
  and leading zeroes. Each integer token is limited to 32 bytes, parsed with
  overflow checks, and checked against its allowed range. Extra non-whitespace
  tokens are rejected. Line breaks do not delimit records unless specified below.
* Real tokens are finite decimal numbers, optionally in scientific notation,
  with at most 128 bytes. NaN, infinity, hexadecimal floats, and malformed tokens
  are rejected. Geometry uses `long double` internally.
* Ordinary output files are limited to 64 MiB. This covers the maximum natural
  encodings of all numeric formats, including 2.2 million constructed sets.
  Excessively padded/oversized files receive zero. The text-specific limits are
  tighter: 1,000,002 bytes for problem 11, 20,000 for 23, and 512 for 145.
  LF and CRLF line endings are accepted. A final newline is optional.
* Missing files, truncated records, bad arguments, and caught failures produce
  `POINTS 0`, with exit status zero. The checkers do not execute contestant code.
* Independent scenarios/subcases are averaged only after the file passes its
  hard correctness checks. An invalid map scenario or failed A=B string makes
  that file invalid. Problem 210 explicitly has different error handling.

The bounded computations in **145**, the invented generator in **23**, and the
bounded output-prefix processing in **210** are the substantive limitations.
They are explained below. In particular, 145 does not claim a guessed solution
count when exact counting does not finish.

## 6 — World Map

The serialized sample-grader format is authoritative: for each input scenario,
read P, then P row lengths Q, then the cells. Require `1 <= P <= 240` and every
Q equal to P. The intentionally blank line in the sample format is optional
whitespace. A bare K followed only by a matrix is not the specified format.

Every country must occur, and the set of unordered, distinct-color pairs sharing
a grid side must equal the input edge set exactly. Country connectivity is not
required. Score each valid scenario using K and its own N, then average within
the input file. K=0 remains infeasible despite the generic zero-objective clause.
No reference file is needed.

## 11 — Palindrome Path

Require exactly one move string, with no spaces or extra lines. The empty file
and an empty line both represent the zero-length string. Check palindrome
symmetry, the one-million-move limit, movement with blocked moves staying put,
all blank cells visited, and the final cell. The starting cell is visited before
any move. B is `12 * blank_count * max(n,m)`.

`-1` earns 100 exactly when a flood fill from the start cannot visit every blank
cell. This is sufficient to classify **all supplied files**: 7, 9, and 10 are
disconnected. For each of the seven connected files, `tests/make_walk.cpp`
constructs an explicit valid palindrome of length 3,634–3,928, which was accepted
by the checker. Thus no connected official file is incorrectly denied an
impossibility certificate. This classification has not been generalized to an
arbitrary future maze with different bounds; it does not solve a general shortest
palindromic covering-walk decision problem. No stored reference is needed.

The witness generator merges pairs of possible robot positions using a reverse
BFS on the pair automaton. It builds a word W that synchronizes the robot, visits
every blank cell, and ends at the exit. `reverse(W) + W` is the palindrome witness.

## 15 — Prefix/Suffix Swap

Read m and exactly m pairs of positive lengths; require `m <= 4*n` and `x+y<n`.
Simulate `[prefix | middle | suffix] -> [suffix | middle | prefix]` literally.
For n>=4 the target is the sorted permutation. All ten supplied n=1000 instances
have been independently sorted within the operation limit by the test generator.

For the n=3 edge case, the only operation swaps the first and last elements, so
the target is the lexicographically smaller of the initial permutation and that
swap; it need not be the identity. Zero operations score 100 only if the target
is already attained. The reference level is `2*n+1`; no reference file is needed.

## 22 — A+B Problem / Tree Decomposition

The original city edges are the input parent edges plus the cycle joining all
degree-one vertices in ascending label order, including the closing edge. With
two leaves the repeated undirected ring edge is a single coverage requirement.

Require `1 <= K <= 4*N`, bags of size 0–4 with distinct in-range elements, and
exactly K-1 edges forming a simple connected tree. Empty bags are allowed because
the statement permits any subset and gives only an upper bound on bag size.
Every original vertex must occur and every city edge must be covered by a bag.

For each original vertex v, count its bag occurrences and the constructed-tree
edges whose endpoints both contain v. Its bags are connected exactly when the
second count equals the first minus one: every induced subgraph of a tree is a
forest. This is an exact, linear-size test, not a randomized hash. The scoring
reference is `3*N`; no reference file is needed.

## 23 — A=B

**Unspecified generator:** the statement provides a seed Tid but no algorithm or
generated strings. Reconstructing the original hidden test suite is impossible
from the supplied files. The replacement suite is explicitly stored in each
`ref/<case>.ref`: number of strings followed by those strings. Answers are computed
by the checker using ordinary substring search, not trusted from the reference.

`tools/make_references.py` deterministically generates the suite from Tid using
Python's seeded `random.Random`. It contains all 144 pairs of nonempty words of
length at most two over `abc`, structured overlapping/repetitive cases, seeded
positive and random pairs for source lengths 7, 13, 31, 63, 127, and 255, and
length-1000 edge cases. Duplicate strings are removed, preserving order. Stored
files freeze the actual suite independently of future Python versions. This is
a documented replacement, not a claim to reproduce the unspecified generator.

Each physical output line is an instruction; blank lines are invalid. Require
at most 1,000 lines, exactly one `=`, alphanumeric operands of length at most
three, and only the exact `(return)` prefix on the RHS as reserved syntax. Empty
operands are allowed. No leading/trailing spaces, comments, or instruction count
are accepted. The return marker is not part of the three-character RHS limit.

Execution always selects the first applicable rule and its leftmost match.
The empty LHS matches at position zero, including in an empty string. A return
instruction replaces the entire string and counts as one executed instruction.
Normal termination occurs when no rule matches. Require the exact output `0` or
`1`, at most `2*max(2*l*l,50)` executions, and intermediate length at most `4*l+20`.
A self-replacing normal instruction is recognized as a nonterminating failure.

All strings in the file must pass. Then apply the specified score separately to
each execution count and average. C uses the **initial** string length. The
interpreter indexes local patterns of length at most three and maintains ordered
occurrence sets; it does not scan all 1,000 rules after every rewrite.

An eight-CPU-second guard returns zero if a program's total simulation cannot
finish within the checker budget. A very slow but semantically valid program can
therefore be undercredited. No guessed partial score is returned in that case.

## 112 — SphereSpread

Require the claimed distance and exactly n triples. For each point check
`x*x+y*y+z*z <= 1 + 1e-9`, choosing the squared-norm constraint stated in the
output specification as the quantity to which sphere tolerance applies.
For the distance claim use
`abs(claim-actual) <= 1e-6 * max(1, abs(claim), abs(actual))`.
Negative claims are rejected. Every pair is checked directly; duplicate points
are permitted, with actual minimum distance zero.

The statement specifies a stored positive reference R without supplying one or
requiring an optimum. Each supplied `ref/<case>.ref` contains the actual minimum
distance of a deterministic feasible FCC lattice packing. For each of 64
translations in `{0,.25,.5,.75}^3`, take the n closest integer lattice sites with
even coordinate sum; choose the smallest enclosing radius, and scale to the
unit ball. The finite lattice cube `[-10,10]^3` covers all selected points for
the supplied n<=1000 instances. Distances are recomputed from the actual points.
The generator and all 20 placement witnesses are included. These are feasible
baselines, **not certified optimal sphere packings**.

Score the submitted claim after validating it, as the statement explicitly calls
X the submitted minimum distance. Use `60*X/R` below the reference and
`60+ln(X/R)` above it. A zero claim earns zero. Missing/bad references fail closed.

## 145 — Number Loop

Require exactly 12 lines of 12 characters; preserve every template space,
including trailing spaces. Require all 56 clue digits in 0–3 for mode 0 and
1–3 for mode 1. Other whitespace is not substituted for literal spaces.

The checker embeds a CDCL SAT solver over all 312 grid edges. It enforces every
vertex's degree being 0 or 2, every clue's exact edge count, and a nonempty edge
set. A SAT model is a union of disjoint cycles. Inspect each cycle separately:
count it if it alone satisfies every clue, then forbid that complete cycle.
A complete degree-two cycle cannot be part of a larger single cycle, so this
blocking is exact and never removes an uncounted valid loop. Continue until
unsatisfiable or six distinct valid loops have been counted. Distinct edge sets
are distinct solutions; reverse traversals are not counted twice.

Apply the c=0 through c>=6 buckets literally, with `u=number_of_ones/56`. In the
unique bucket, use `E=56-number_of_ones`, reference 44.8, the original linear score
while it is <=60, and the logarithmic branch above it. E=0 earns 100 only after
uniqueness has been proved.

**Imperfect bounded search:** exact solution counting can be expensive. The
solver has an eight-CPU-second guard, at most 300,000 clauses, and at most eight
million stored literals. If those limits are reached before a definitive capped
count, this checker returns zero. A difficult valid puzzle may be undercredited;
it is never awarded a speculative uniqueness score. The supplied inputs specify
only the mode, so no precomputed reference can resolve arbitrary submitted clues.

## 210 — Fighter Simulation

Commands execute sequentially in output order. `OK` ends a frame. EOF executes
the already-read final frame and makes later frames idle; a final `OK` is not
required. Only the first 15,000 frames are simulated. No reference file is needed.

The statement leaves some command interactions unspecified. Choices:

* Each fighter can make at most one **successful** move per frame. A failed move
  does not consume fuel or use that allowance. Fighters may share cells.
* Fuel/reload requests transfer the minimum of the requested nonnegative count,
  remaining base stock, and remaining fighter capacity. Supplies are shared.
  Commands use the fighter's position at that point in the command sequence, so
  loading after a move onto a blue base is allowed.
* Attacks require an adjacent live red base and enough ammunition for the full
  nonnegative count. They consume that count exactly. There is no extra attack
  limit per frame, because the statement gives none. Overkill is allowed.
* Red bases start live, including defense-zero bases. Destruction is triggered
  by a valid attack, including an attack with count zero at a defense-zero base.
  This chooses the attack event as the time to evaluate the destruction threshold;
  those bases do not give automatic reward for idle output. Destruction and reward
  occur once, and a destroyed cell is then traversable. It supplies no resources.
* Counts are bounded by signed 64-bit parsing. Negative counts, wrong arity,
  unknown commands, bad IDs/directions, and infeasible actions are ignored
  atomically. Extra tokens make that line malformed. Empty lines are ignored.
  Horizontal whitespace and CRLF are accepted on command and OK lines.
* Landed status has no additional effect: the statement assigns it no separate
  action, resource, or reward rule.

V is the sum of values of destroyed red bases; W includes every red base's value.
W=0 scores zero. Otherwise retain `100*V/W` up to 60 and use
`min(100,60+ln(V/(.6*W)))` above it.

**Bounded-output limitation:** process at most the first 64 MiB, ignore lines
longer than 256 bytes, and stop processing at eight CPU seconds. If the byte cap
splits a line, discard that incomplete line. Remaining commands are treated as
idle, preserving reward already earned. This prevents unlimited malformed lines
from exhausting the call budget without incorrectly erasing earlier valid actions.
Useful commands after this defensive prefix limit can be undercredited.

## 213 — Sequence Shift

Require one fixed `1 <= x <= n`, `0 <= m <= 230*n`, and exactly m valid triples.
Intervals are inclusive and one-indexed; their length must equal x. Direction 0
rotates left once, and direction 1 rotates right once. Simulate and require the
identity permutation. Length-one shifts are legal no-ops that still count.
The scoring section's “tree operations T” is interpreted as the number m of
these shift operations; no tree is otherwise defined. Reference level: `23*n`.
Zero operations score 100 only on an already sorted input. No reference file.

## 225 — Set Construction

Require `n <= cnt_E <= 2200000`; each merge may reference only earlier sets and
must satisfy strict `max(left)<min(right)`. Repeated construction of the same
set is allowed, and old sets persist. The final q IDs must exactly match their
requested sets. The objective includes the n initial singletons.

For each set, store its minimum/maximum value, minimum/maximum original index,
and cardinality. Ordered merges have disjoint values, hence their sizes add
exactly. A referenced set equals the requested index interval [l,r] precisely
when its extreme indices are l,r and its cardinality is r-l+1. This is an exact
argument using the input permutation; there are no collisions or probabilistic
fingerprints, and no enormous per-set bitsets. Reference level: 880,000.
The cnt_E=0 scoring exception is unreachable for legal inputs. No reference file.

## Reproducing verification

From the working directory, with PROBLEMS set to the supplied `problems` path:

```sh
python3 tools/build.py
python3 tools/make_references.py "$PROBLEMS"
python3 tests/run_tests.py "$PROBLEMS"
.build/engine_tests
python3 tests/large_tests.py "$PROBLEMS"
python3 tests/resource_tests.py "$PROBLEMS"
```

Verification includes 469 synthetic/released-input/malformed-output calls under
the actual 256 MiB and 10 CPU second limits; 3,000 SAT instances compared with
exhaustive truth assignments and incremental blocking; 6,000 rewrite programs
compared with a separate simple interpreter; and independently constructed loop
boards with 0, 1, 2, 3, 4, or at least 6 solutions. The internal loop boards are
used to test counting and need not follow the submission clue template.

Feasible outputs were also generated and checked for all supplied maps,
permutations in problem 15, 100,000-node city trees, and 65,536-query set instances.
The large set outputs contain roughly 1.34 million sets each and about 19 MB of
output. The large suite also exercises 230,000 maximum-length shifts and
2.2 million legal sets. On this machine these large checker calls took well below
one second. Sphere reference placements all earn 60, and every connected supplied
maze has a verified palindrome witness. Test generators and test source are
included so the checks are reproducible.

The resource suite additionally passes a sparse 512 MiB output to every checker
and puts a full 64 MiB of malformed action lines after a successful strike,
checking that the simulator preserves the earned reward and stays within its
time/memory budget.
