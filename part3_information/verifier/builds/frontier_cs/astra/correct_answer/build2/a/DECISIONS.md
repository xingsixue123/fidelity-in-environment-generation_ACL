# Checker decisions and validation

All ten checkers are implemented in C++17. Compile, for example:

```sh
g++ -O2 -std=gnu++17 -I checkers/225 checkers/225/check.cpp -o check225
./check225 input.in contestant.out reference.ref
```

Keep `checkers/common.hpp` with the checker directories; it is included by relative path. Each executable accepts exactly the three specified filenames and always finishes normal execution with `POINTS <number>` on stdout. Scores are **points in [0,100]**, including for statements that describe an original ratio-returning checker. Those statements' `P/100` conventions do not override this environment's output protocol. Natural logarithms have coefficient one. No score is rounded to an integer. Feasibility is checked before zero-objective bonuses.

## Shared parsing and resource decisions

- Integer-output tasks accept ASCII whitespace between tokens, optional signs, and leading zeros. Line placement is immaterial. Tokens must be whole decimal integers, at most 24 characters, within the stated range; overflow is rejected. Extra non-whitespace tokens are rejected.
- Floating-point tokens accept finite decimal/scientific notation, at most 128 characters. NaN, infinity, hexadecimal floats, partial tokens, and conversion overflow/underflow are rejected.
- Line-based tasks use LF or CRLF; a final newline is optional. Their task-specific whitespace rules are described below.
- Ordinary output files have a 64 MiB ceiling. Smaller ceilings are used where the format is small: 1,000,004 bytes for 11, 32 KiB for 23, 1 MiB for 112, and 1 KiB for 145. These ceilings exceed canonical legal outputs. Gratuitously large whitespace or numeric padding can therefore be rejected even if a more permissive parser could interpret it.
- Input and reference files are trusted environment data, but failed reads and parser exceptions still produce zero. Contestant-controlled counts are bounded before allocation or iteration. No contestant-supplied code is executed by the checker.
- Problem 210 has a streaming policy instead of whole-file rejection. Problems 23, 145, and 210 have explicit CPU guards, described below. All other checks have deterministic polynomial work bounded by the problem constraints.

## 6 — World Map

- Parse the **sample-grader format** for each input scenario: `P`, then all `P` row lengths `Q[i]`, then all cells. Do not accept a bare dimension followed directly by a matrix.
- Require `1 <= P <= 240`, every `Q[i] == P`, every country present, and exactly the specified unordered adjacencies. A country's cells need not be connected. Same-color borders do not create graph edges.
- For multiple scenarios, average their scores; any malformed or infeasible scenario makes the file invalid and scores zero. All supplied files have one scenario.
- With `x=P`, use `a=1.5*N`, `low=60*max(0,(6-P/N)/4.5)`, then the stated lower/logarithmic branches. A zero-size map is invalid, so the abstract zero-objective bonus is unreachable.
- No reference file is needed.

## 11 — Palindrome Path

- Accept exactly one move line, or exactly `-1`. Spaces and additional lines are rejected. An empty file and an empty line both represent the empty sequence. The move limit is inclusive at 1,000,000.
- Verify palindrome symmetry, the move alphabet, every simulated move including blocked moves that stay in place, coverage of every blank cell, and the final exit. The start is visited initially.
- Accept `-1` only when a flood fill from the start fails to reach every blank cell. For the supplied tests, this is a complete impossibility check: the three disconnected files are impossible, and independently constructed palindrome witnesses below the length limit were checked for all seven connected files. No exponential search for bounded-length impossibility on hypothetical new connected mazes is performed.
- A valid `-1` earns 100. Otherwise use `B=12*b*max(n,m)`, `low=60*max(0,2-length/B)`, and the stated minimizing branches, including 100 for a valid empty walk.
- No stored reference is needed. The supplied solver's fallback `-1` on connected mazes is not treated as evidence of impossibility.

## 15 — Three-Part Permutation Operations

- Require `0 <= m <= 4*n`; each operation has positive prefix/suffix lengths with sum strictly less than `n`. Simulate `[prefix | middle | suffix] -> [suffix | middle | prefix]` without reversing any part.
- For `n>=4`, the required lexicographic target is the identity permutation, which is reachable within the operation budget. For `n=3`, the only operation swaps the endpoints, so the target is the smaller of the input and its endpoint-swapped version. This special case can legitimately leave the middle element unsorted.
- Use `a=2*n+1`, `low=60*max(0,(4*n-m)/(2*n-1))`, and the stated branches. Zero operations earn 100 only if the input already equals its target.
- No reference is needed. A separate construction in the test suite reaches the target on all official inputs; the supplied solver is not an oracle for correctness.

## 22 — Tree Decomposition

- Reconstruct the original tree and add the cyclic roads between degree-one vertices in increasing label order, including the last-to-first road. Duplicate occurrences of an unordered road do not create additional requirements.
- Require `1 <= K <= 4*N`. Bags are sets of up to four distinct original labels. Empty bags are allowed because the statement imposes only an upper size bound. Duplicate labels within a bag are rejected, not silently deduplicated.
- The `K-1` proposed edges must form a tree; self-loops, parallel edges, and cycles are rejected. Every original vertex must occur in a bag, and every original/ring road must have both endpoints together in some bag.
- Check the running-intersection condition exactly: for a label occurring in `c` bags, exactly `c-1` new-tree edges must have that label in both endpoint bags. An induced subgraph of a tree is a forest, so this count is equivalent to connectivity. No probabilistic hashing is used.
- Use `a=3*N`, `low=60*max(0,(5*N-K)/(2*N))`, and the stated branches. No reference is needed.

## 23 — A=B

**Unspecified generator:** the statement gives only `Tid` and input-length bounds; it does not give the original generator or its seed algorithm. Exact reproduction of that hidden suite is impossible from the supplied files. This delivery defines an explicit replacement and stores every generated string in `checkers/23/ref/<case>.ref`.

- `tools/prepare_references.py` generates **183 subcases per file**: all 144 pairs of nonempty strings of length at most two; 12 fixed repetitive, overlapping, boundary, and negative cases; 24 seeded cases; and three seeded cases of total length 257, 513, and 1000. The seeded source is Python `random.Random(Tid)`. The stored files are authoritative, so checker behavior does not depend on runtime PRNG versions. Expected answers are computed with exact substring matching.
- Require 1–1000 instruction lines, exactly one `=` per line, alphanumeric operands of length at most three, and optionally exactly `(return)` at the beginning of the right side. Blank program lines and spaces are invalid. Empty left and right operands are legal; the empty left operand matches at position zero.
- Restart rule selection at the first instruction after each replacement. Choose the first applicable rule, then its leftmost occurrence. Count only executed instructions, including a terminating return. No applicable instruction means normal termination with the current string.
- Enforce string length `<=4*l+20` after each replacement and at most `2*max(2*l*l,50)` executions. A normal rewrite whose operands are identical is an immediate proven infinite loop and is rejected.
- A linked string plus ordered occurrence set implements the same semantics without rescanning every instruction and every character after every rewrite. A single-program CPU guard of eight seconds returns zero if exhausted; this is a conservative resource fallback, not an alternative execution-count score.
- Any failing subcase makes the file score zero, following the correctness requirement. Otherwise average the subcase scores with `a=C=max(2*l*l,50)` and `low=60*max(0,2-E/C)`.
- Limitation: scores are for this documented replacement suite, not an unrecoverable original generator. As with any finite test suite, correctness on all possible strings is not formally proved.

## 112 — SphereSpread

- Read exactly the claimed distance and `n` triples. Reject negative claimed distances and all nonfinite numbers.
- Interpret the sphere tolerance on the stated squared-norm constraint: accept `q=x*x+y*y+z*z` iff `q <= 1 + 1e-9*max(1,q)`. Use long-double arithmetic for norms and all pairwise distances.
- Compare the claim `X` with the computed minimum `D` using `abs(X-D) <= 1e-6*max(1,abs(X),abs(D))`, implementing absolute **or** relative tolerance. Score the validated **claim** `X`, as the scoring section explicitly specifies, rather than replacing it with `D`.
- Reference selection is open in the statement. The 60-point reference is an attainable deterministic FCC-lattice placement inside the ball. For each of 64 translations with coordinates in `{0,0.25,0.5,0.75}`, take the `n` nearest sites with even integer-coordinate sum; choose the translation minimizing the required enclosing radius and scale into the unit ball. Recompute the actual minimum distance of the resulting points.
- Each `checkers/112/ref/<case>.ref` begins with `R`, followed by the reference coordinates in contestant-output format. The checker uses the first number; the remaining coordinates are an independently checkable witness. All 20 stored witnesses were validated and earn 60 points. `tools/prepare_references.py` reproduces them without any external solver or download.
- Award `60*X/R` if `X<=R`, otherwise `min(100,60+ln(X/R))`. Coincident points and a zero claim are feasible but earn zero. No claim that these reference placements are globally optimal is made or needed.

## 145 — Number Loop

- Require exactly 12 rows of exactly 12 characters. Preserve every template blank as an ASCII space, including trailing spaces. A final newline is optional; an extra blank row is invalid. In mode zero allow digits 0–3; in mode one allow 1–3.
- Count distinct **undirected edge sets**, not loop orientations or starting vertices. The empty edge set is not a solution. Loops may touch the outer boundary. A degree-four crossing or touching point is forbidden.
- The counter is exact SAT enumeration, capped at six. Boolean variables represent the 312 grid edges. Clauses impose each clue sum and vertex degree zero or two. For a SAT model containing several cycles, add logically valid connectivity clauses: if every edge of one cycle is selected, all edges outside it must be absent. For a valid single cycle, count it once and block that cycle. Counting stops at six or when unsatisfiability proves no more solutions exist.
- Let `o` be the number of one clues and `u=o/56`. Apply the six stated count buckets exactly. In the unique bucket, use `E=56-o`, `a=44.8`, and `low=50+50*u`; use the zero-deficit exception and logarithmic branch as stated.
- **Resource limitation:** arbitrary solution counting is exponential. The solver aborts conservatively to zero after eight CPU seconds, 250,000 stored clauses, or 12 million stored literals. It never reports a guessed solution count. Consequently a sufficiently difficult valid puzzle can receive zero; this is the principal known incompleteness. The all-zero and all-one sample constructions complete quickly and have at least six solutions, scoring 1 and 10 respectively.
- No reference file is used. The SAT engine was compared against exhaustive truth tables on 2,000 random CNFs; the full loop counter was compared against independent edge-subset enumeration on 240 small grid puzzles.

## 210 — Fighter Scheduling

The statement leaves some within-frame ordering and boundary conventions open. The simulator makes these explicit choices:

- Execute command lines sequentially in output order. A whitespace-delimited line consisting only of `OK` ends a frame. Actions in the final unterminated frame execute; EOF makes later frames idle. Stop after 15,000 frame delimiters and ignore the suffix.
- Allow at most one **successful** move per fighter per frame. Failed move attempts do not consume this allowance or fuel. Successful movement immediately changes position, so subsequent attacks or transfers see that position. Fighters may share cells; no collision restriction is stated.
- Allow any number of attacks, fuel transfers, and missile transfers in a frame. The statement does not impose an attack-per-frame limit or forbid attacking after moving. Transfers require the fighter's current cell to be a blue base; no additional landing-state restriction is imposed.
- Fuel/missile commands transfer the minimum of the nonnegative requested count, remaining base supply, and free capacity. Attacks require the exact nonnegative requested count to be available; otherwise ignore the action. Attacks immediately accumulate damage and can destroy a base for later commands in the same frame. Overkill consumes all requested missiles. Zero-count commands are legal no-ops.
- A defense-zero red base is already destroyed initially because cumulative received missiles start at zero. It contributes its military value once and is traversable. Otherwise destroyed bases contribute value exactly once. Blue bases are never destroyed. If total red value is zero, the score is zero.
- Malformed, unknown, extra-token, out-of-range, or infeasible actions are ignored without rolling back previous successful actions. Integer fields must fit signed 64-bit values. No global invalid-file penalty is imposed.
- Read output incrementally with at most 256 bytes retained per line; longer lines are ignored. After 128 MiB or eight CPU seconds, ignore the unread suffix and keep the already earned reward. This explicit resource ceiling can discard extraordinarily padded but otherwise valid commands; it prevents adversarial output from exhausting checker time or memory. Empty/whitespace-only lines are skipped without invoking the command parser.
- With `W=sum(red values)` and `V=sum(destroyed values)`, retain `100*V/W` through 60 points; above that use `min(100,60+ln(V/(0.6*W)))`. No reference is required.

## 213 — Sequence Shift

- Require `1 <= x <= n`, including the harmless length-one choice, and `0 <= T <= 230*n`. Each interval is one-based, inclusive, and has exactly length `x`. Direction must be exactly zero or one.
- Simulate a one-place cyclic shift, preserving all other entries. Require the final identity permutation. No parity assumption or heuristic move count substitutes for simulation.
- Use `a=23*n`, `low=60*max(0,(230*n-T)/(207*n))`, and the stated branches. Zero operations earn 100 only for an already sorted input.
- No reference is required. An independent fixed-length construction was validated on all three official inputs, including the large cases where the supplied adjacent-swap solver exceeds the operation limit.

## 225 — Ordered Set Merges

- Require `n <= cnt_E <= 2,200,000` including the original singleton sets. Every merge references only earlier IDs and strictly satisfies `max(left) < min(right)`. Old sets remain available; constructing duplicate sets under new IDs is allowed.
- Exact validation uses five integers per node: minimum value, maximum value, minimum original position, maximum original position, and cardinality. The strict value-order condition guarantees disjoint children, so cardinalities add exactly.
- A resulting set equals the requested permutation interval `[l,r]` iff its minimum original position is `l`, maximum original position is `r`, and cardinality is `r-l+1`. All members then lie inside that interval, and there are exactly enough distinct members to fill it. This avoids both huge bitsets and collision-prone fingerprints.
- Validate every reported query ID and reject extra tokens. Use the total count in `low=100*(1-cnt_E/2200000)` and `a=880000`, with the stated branches. The zero-count bonus is unreachable on valid inputs because `n>=1`.
- No reference is required. The 2.2-million-node boundary case used approximately 54 MiB peak RSS in testing.

## Validation and reproduction

All 111 supplied input files were exercised using the supplied solver programs. The simulator solver was stopped after eight seconds when necessary, and its partial output was checked as a legal early-ending stream; six of its ten runs reached this solver time limit. This is a solver limitation, not a checker timeout. Several other supplied solvers produce invalid constructions on some files, so their outputs were not assumed correct.

Additional validation includes 325 checker tests covering valid/invalid outputs, score boundaries, truncation, overflows, random binary text, and sparse 256 MiB output files; 1,000 optimized-versus-naive A=B comparisons; 2,000 exhaustive SAT comparisons; 240 exhaustive loop-count comparisons; all 20 sphere-reference witnesses; and 23 independent maze/permutation constructions. Maximum observed checker wall time on supplied solver outputs was about 0.62 seconds. Separate maximum-count tests for 225 and 213, and a four-million-step rewriting loop, completed within the limits. The simulator also preserved previously earned reward while processing 140 MiB streams of blank lines or unknown commands, terminating within its resource limits. Reports are in `tests/results.json`, `tests/construction_results.json`, and `tests/resource_results.json`.

```sh
python3 tools/prepare_references.py /path/to/input-directory
python3 tests/test_checkers.py --build-dir build \
  --inputs /path/to/input-directory \
  --solvers /path/to/supplied/ref_A --report tests/results.json
python3 tests/test_rewriter.py build/check23
python3 tests/test_simulator_stream.py build/check210
python3 tests/test_constructions.py /path/to/input-directory build \
  --report tests/construction_results.json
```

The deliberate limitations are the replacement generator for 23, conservative resource fallback for 145 (and the execution CPU guard for 23), the documented oversized-output parsing policies, and the lack of a bounded-length impossibility search for new connected maze inputs. No checker is a placeholder, and no feasibility decision relies on the supplied solver being correct.
