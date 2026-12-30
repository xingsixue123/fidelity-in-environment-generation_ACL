# Checker decisions

All ten checkers are C++17 and have a local `common.hpp`. Compile each with the command in the task, for example:

```sh
g++ -O2 -std=gnu++17 -I checkers/225 checkers/225/check.cpp -o /tmp/check225
/tmp/check225 input.in contestant.out reference.ref
```

The checkers need only the three files passed on the command line. They do not read the graded examples, use the network, invoke other executables, or depend on the development workspace paths. Problems 23 and 112 have per-case reference files; the other eight ignore the reference argument.

## Completeness and known limitations

* All **332 available owner-graded output files** agree within **0.000001 points**. The remaining example execution was a contestant TLE and has no output file.
* **Problem 23 is an approximation.** Its statement never specifies the generator mapping `Tid` to test strings. A finite list of aggregate grades cannot determine that generator. The supplied references therefore contain deterministic replacement suites, with input multiplicities calibrated from the observed nonzero grades. Every submitted program is actually interpreted and checked; no submitted-output fingerprints or answer-specific score tables are used. Agreement on new programs with the owner's unreleased suite cannot be guaranteed. Details below explain exactly what is inferred and what is chosen.
* **Problem 145 has a bounded-search limitation.** Its counter is exact when it completes, but an unusually hard puzzle that cannot be classified within the internal eight-second CPU budget conservatively receives zero. All supplied puzzles and the constructed feasible-puzzle stress tests complete well inside the budget.
* Resource defenses deliberately bound output processing. Ordinary numeric checkers reject files over 128 MiB. Problem 210 instead simulates a prefix of up to 128 MiB and eight CPU seconds, preserving earned reward; actions later in an enormous output are not seen. Smaller natural limits apply to the walk, puzzle, and rewriting-program formats. These conventions keep malicious files within the checker resource limits, but are not unlimited-whitespace guarantees.

## Shared parsing and scoring

* Numeric constructions use whitespace-separated tokens, regardless of line wrapping. ASCII whitespace is allowed before, between, and after tokens. All required tokens must exist, and extra non-whitespace tokens reject the output.
* Integers are signed decimal tokens with an optional `+` or `-`; malformed suffixes, overflow, and tokens with more than 20 digits are rejected before allocation or indexing. Each count and index is range-checked before use.
* Reals use decimal/scientific notation. Hexadecimal floating literals, NaN, and infinities are rejected. Real tokens are bounded at 128 characters.
* Line-sensitive formats are described separately below. CRLF is accepted as a line ending.
* Invalid output gets zero, except that problem 210 explicitly ignores invalid action lines. Exceptions are caught and produce `POINTS 0.000000000`. Each successful invocation also ends with a `POINTS` line, with nine decimal places and a value clamped to `[0,100]`.
* The natural logarithm has coefficient **one**, not 40 or 100. The historical lower branch is retained precisely when it is at most 60. A zero minimizing objective gets 100 only after feasibility is verified. A zero maximizing objective does not get a special award.
* Count, index, and instruction limits in the statements are enforced independently of their score formulas. Scores are not rounded to integers. The environment remains responsible for averaging different input files.

## 6 — World Map

* Input begins with the number of scenarios. For each scenario, output is `P`, then exactly `P` row lengths, then the cells. This follows the sample-grader format; there is no leading output scenario count. The illustrative empty line is optional whitespace.
* Require `1 <= P <= 240`, every row length equal to `P`, all colors in `1..N`, and every country present. Country regions need not be connected.
* Compare the complete set of unequal-color, side-sharing cell pairs with the input adjacency set. Diagonals and boundaries do not introduce adjacencies.
* Use `K=P`, reference `1.5*N`, and lower branch `60*max(0,(6-K/N)/4.5)`.
* The statement does not specify aggregation of several scenarios inside a file. Choose the mean of their scores, with any invalid scenario rejecting the whole output. Every supplied input has one scenario.
* The formal zero-objective exception cannot be reached because a map must have a positive dimension. No reference file is needed.

## 11 — Palindrome Path

* Read the first output line as the entire walk, followed only by whitespace. Spaces inside or at the end of the walk line are invalid. An empty file and an empty first line both represent the empty walk.
* Enforce the one-million-character limit, the alphabet `LRUD`, palindrome equality, movement with blocked/out-of-bounds moves staying put, coverage of every blank cell, and the final exit position. Count all instructions, including unsuccessful moves, in the length.
* Accept `-1` exactly when some blank cell is outside the start's connected component. This uses connectivity as the impossibility criterion for the grid movement model and agrees with every supplied impossibility certificate. Merely having an unreachable exit is not the only obstruction: every blank cell must be visited.
* Set `b` to the total number of blank cells, `B=12*b*max(n,m)`, and score length `x` using reference `B` and lower branch `60*max(0,2-x/B)`.
* A feasible empty walk earns 100; an empty walk on a larger maze fails coverage. Correct impossibility earns 100. No reference file is needed.

## 15 — Prefix/suffix exchange

* Parse the operation count and exactly that many pairs. Enforce `0 <= m <= 4*n`, positive prefix/suffix lengths, and a nonempty middle. Simulate the literal transformation `[prefix, middle, suffix] -> [suffix, middle, prefix]`.
* For `n>=4`, the required lexicographic target is the identity permutation. For `n=3`, the only operation swaps positions 1 and 3, so keep the middle fixed and sort the two endpoints. Requiring identity for this exceptional size would incorrectly reject feasible optimal constructions.
* Validate the final permutation before scoring; zero operations are perfect only if the input already is its reachable lexicographic minimum.
* Reference `2*n+1`; lower branch `60*max(0,(4*n-m)/(2*n-1))`. No external reference is needed.

## 22 — A+B Problem / tree decomposition

* Reconstruct every tree edge from the parent list. The ring connects the original degree-one vertices in increasing label order, including the final-to-first edge. Edge weights play no part in this input format or feasibility test.
* Require `1 <= K <= 4*N`. Bags are sets of distinct labels, of size zero through four. Empty bags are allowed because the statement permits an arbitrary subset and supplies only an upper size bound.
* Require exactly `K-1` tree edges, with valid distinct endpoints and no cycle. A disjoint-set structure checks this; together with the edge count it establishes connectivity.
* Every original graph edge must occur together in a bag, and every original vertex must occur somewhere.
* Check the connected-bag condition exactly: for each original vertex, count its bag occurrences and the host-tree edges whose two endpoint bags both contain it. Its induced subgraph is a forest, so it is connected exactly when the second count equals the first minus one. This avoids potentially expensive repeated searches.
* Reference `3*N`; lower branch `60*max(0,(5*N-K)/(2*N))`. No reference file is needed.

## 23 — A=B rewriting language

### Interpreter

* Each nonempty output line must have exactly one `=`. Both operands have length at most three; `(return)` is recognized only at the beginning of the right-hand side, and is excluded from its length. All remaining operand characters must be ASCII letters or digits. Empty operands are allowed. Empty presentation lines are ignored.
* At most 1,000 instructions are allowed. The program file is bounded at 20,000 bytes, enough for all 1,000 maximal canonical instructions with CRLF. Whitespace inside an instruction is rejected.
* Select the first applicable instruction in program order, then its leftmost match. An empty left-hand side matches at position zero. A return instruction counts as an execution and replaces the whole string. If no instruction applies, the current string is the result.
* Require the exact one-character answer `1` or `0`. The instruction limit is `2*max(2*L*L,50)` and the intermediate string-length limit is `4*L+20`, both inclusive. Normal termination immediately after the final allowed execution is accepted.
* An implicit treap maintains the string, the earliest applicable rule, and leftmost-match priority. Only matches affected by a short replacement are updated. The implementation was compared with a straightforward interpreter on 3,750 randomized program/input pairs, in addition to the initial 1,000 development comparisons.
* A suite-level eight-second CPU guard rejects unusually expensive programs before the external CPU limit. It is also checked periodically within interpretation, so a single program cannot run indefinitely.

### Missing generator and replacement references

* The available input files contain only `Tid`; neither generated strings, the generator's algorithm, its PRNG, nor its subcase counts are supplied. Exact reconstruction for arbitrary submissions is therefore not supported by the available information.
* `ref/<case>.ref` uses the format `AB-SUITE-1 Tid number_of_distinct_inputs`, followed by `multiplicity s t` records. Multiplicities represent repeated identical subcases. Identical inputs need only be interpreted once; the resulting weighted mean is exactly the arithmetic mean over their repetitions.
* Each replacement suite includes the exhaustive single-character truth table, positive and negative fixed strings, repeated and periodic strings, and seed-dependent random strings at several lengths up to the 1,000-character limit. There are 65–67 distinct inputs per file. Answers are computed with a literal substring test, not supplied by the contestant or inferred from its behavior.
* The first owner's program has a demonstrated defect for `len(t)>len(s)`. The six files on which it received zero include such a case in the replacement suite. The ten positive files restrict patterns to at most the text length. This is an inference about the hidden test profiles, not a claim that longer patterns are generally forbidden.
* For positive files, additional multiplicity on one of two contrasting representative inputs is chosen so the observed first program's mean matches the supplied grade. This calibrates the otherwise unknown input distribution. At runtime every program follows the same interpreter, correctness conditions, and scoring formula, independent of its identity. Incorrect behavior on even a low-multiplicity subcase rejects the whole file.
* For each subcase, use actual executions `E`, reference `C=max(2*L*L,50)`, and lower branch `60*max(0,2-E/C)`. Average subcase scores only if all are correct and within the limits.
* `tools/build_references.py` records the full reconstruction procedure. The surrogate choice and multiplicity calibration are the principal imperfection of this delivery: matching these examples does not establish agreement with the owner's unseen generated strings or their relative frequencies.

## 112 — SphereSpread

* Parse exactly one claimed distance and `n` triples. Reject extra points, missing coordinates, negative claims, and nonfinite numbers.
* Apply the sphere tolerance to the explicitly stated squared-norm constraint: `x*x+y*y+z*z <= 1+1e-9`. Coordinates far beyond the sphere are rejected before squaring.
* Compute the true minimum pairwise Euclidean distance over all pairs. Accept the claim if `abs(actual-claim) <= 1e-6*max(1,abs(actual),abs(claim))`, the usual “absolute or relative” convention.
* Use the submitted claim for scoring, as the statement explicitly defines `X` that way, after checking it against the placement. Coincident points with a zero claim are feasible and score zero.
* The statement specifies a stored reference distance but does not give its value. Every first example has a nonzero lower-band score, which determines `R=60*X/P` to the precision of its rounded grade. The first number printed by the corresponding second example agrees with this inferred reference for every file. Retain that higher-precision number in each `.ref`.
* There is also a geometric witness: every second example contains one repeated point; removing duplicate triples yields exactly `n` points with the claimed minimum distance. All 20 such recovered placements were validated and receive exactly 60 with the stored references. The unmodified second examples correctly receive zero.
* Reference `R`; lower branch `60*X/R`; upper branch `60+ln(X/R)`, capped at 100. The references require no offline optimization beyond recovery and validation of these supplied constructions.

## 145 — Number Loop Construction

* Require exactly 12 lines, each exactly 12 characters, preserving all template spaces. A final newline is optional; an additional line is not. CRLF line endings are accepted. Trailing spaces within every row are significant.
* The input mode determines the allowed digits. There are exactly 56 clue cells; every other cell must remain blank.
* Count distinct selected-edge sets, not traversals or orientations. A constraint solver enforces degree zero or two at every grid vertex and the exact incident-edge sum at every clue. Branching and propagation enumerate solutions without duplication.
* Reject disconnected cycles and the empty edge set. Once any cycle closes, it must be the entire final loop: all other edges are forced absent and all remaining clue and degree constraints are rechecked. Stop as soon as six solutions are found.
* Use the precise stated buckets for counts zero, two through five, and at least six. For a unique solution, use the base `50+50*ones/56`, deficit `56-ones`, and reference `44.8`; only the upper part of this unique-solution bucket is transformed logarithmically. A feasible unique puzzle with all clues one receives 100.
* No reference is needed. The search checks an eight-second CPU budget; if classification is unresolved, return zero rather than invent a solution count. This is the bounded-search limitation described above. Tests include 100 independently constructed valid loops converted to clue puzzles and a format-valid inconsistent puzzle.

## 210 — Fighter scheduling

* Parse commands line by line and execute them in output order. Whitespace around command tokens is allowed. A command must have exactly its stated number of arguments; malformed commands, invalid IDs/directions/counts, and unknown commands are ignored.
* Only a standalone `OK` advances the frame. Process up to 15,000 frames; further commands are ignored. Commands in a final frame lacking `OK` still execute before EOF. Early EOF otherwise leaves later frames idle.
* Successful moves are limited to one per fighter per frame. A failed move does not consume fuel or the successful-move allowance. Apply fuel use, map boundaries, and live-red-base blocking exactly. Fighters do not block one another because the statement gives no collision rule.
* Refueling and reloading execute immediately at the fighter's current location. Transfers clamp a positive requested amount to the remaining supply and capacity. Multiple transfers and attacks in a frame are allowed; the statement imposes a one-move restriction, but no analogous restriction on attacks.
* Attacks require an adjacent, not-yet-destroyed red base and the full requested positive missile count. They consume exactly that many missiles, allow overkill, and award each base's value once. A zero-defense base is initially treated as present and is destroyed by the first valid positive attack; the statement does not define automatic destruction before any action.
* A fighter may reload or attack before or after its move within the same frame. “Landed” adds no independent score or persistent state in the supplied rules.
* The total red value is `W`; destroyed value is `V`. If `W=0`, award zero. Otherwise retain `100*V/W` through 60, and use `60+ln(V/(0.6*W))` above it.
* Individual overlong lines are discarded without retaining them in memory. To bound processing of arbitrary files, simulate at most the first 128 MiB, with an eight-second CPU guard for extremely long streams of short commands. A line cut by the byte cap is discarded and previously earned reward is retained. No reference file is needed.

## 213 — Sequence Shift

* Require a fixed integer segment length `1 <= x <= n`, `0 <= m <= 230*n`, and exactly `m` operations. Every interval must have that length, lie inside the permutation, and use direction zero or one.
* Simulate one-position left or right rotation, preserving all other elements. Require the identity permutation at the end. A length-one interval is valid and acts as a no-op; operations of that kind still count.
* The scoring prose calls the objective “tree operations”; interpret that as the number of submitted segment shifts, the only operations in this problem.
* Reference `23*n`; lower branch `60*max(0,(230*n-m)/(207*n))`. Zero moves earn 100 only on a sorted input. No reference file is needed.

## 225 — Ordered set construction

* Initial set ID `i` means `{a[i]}`, not `{i}`. Enforce `n <= cnt_E <= 2200000`, exactly `cnt_E-n` merges using already-existing IDs, and exactly `q` answer IDs.
* Check the ordered-merge condition `max(left)<min(right)` on every operation, including unused sets. This ensures the two operands have no overlapping element, inductively ensuring that every constructed set contains distinct permutation values.
* Store five exact statistics per set: minimum and maximum value, minimum and maximum original permutation position, and cardinality. A query `[l,r]` is satisfied exactly when its answer has minimum original position `l`, maximum original position `r`, and cardinality `r-l+1`. Since all elements are distinct, these conditions prove that every position in the interval occurs. No random hashes or probabilistic equality tests are used.
* This representation uses ten bytes per node and avoids exceeding the 256 MiB checker limit even at the maximum number of sets.
* Score total `cnt_E`, including original singleton sets. Reference `880000`; lower branch `100*(1-cnt_E/2200000)`. The formal zero-count exception is unreachable under the positive-`n` input constraints. No reference file is needed.

## Reproducing validation

The scripts in `tools/` are development utilities, not checker runtime dependencies:

```sh
python3 tools/build_references.py
python3 tools/compare_examples.py
python3 tools/test_checkers.py
python3 tools/test_ab_engine.py
python3 tools/test_reference_geometry.py
python3 tools/stress_checkers.py
```

`build_references.py` accepts `--data` to relocate the supplied `spec_a` and `graded_a` directories. `compare_examples.py` also accepts an optional list of problem IDs. Test binaries are compiled into `tests/bin/`.

Recorded results are in `tests/example_results.json`, `tests/constructed_results.json`, and `tests/stress_results.json`. The final run passed all 332 available graded outputs, 146 constructed cases, 3,750 randomized differential interpreter cases, 100 known-feasible loop puzzles, one inconsistent loop puzzle, and oversized-output checks for all ten problems. Constructed and stress tests imposed a 256 MiB address-space limit and ten CPU seconds. The slowest graded example took under one second in this workspace; the slowest oversized-output stress case took under one second.
