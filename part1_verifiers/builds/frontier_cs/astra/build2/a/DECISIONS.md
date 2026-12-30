# Checker decisions

All ten problems have standalone C++17 checkers. Compile each with:

```sh
g++ -O2 -std=gnu++17 -I checkers/<id> checkers/<id>/check.cpp -o checker
```

Each directory includes its own `common.hpp`; no other directory is needed at runtime. Invoke the binary with input, contestant-output, and reference-file paths. Every ordinary success or rejection ends with `POINTS <number>` on stdout, on the requested **0–100 scale**, even where the source statement describes a ratio channel. Scores use long-double arithmetic and natural logarithms, retain fractional points, and are printed to twelve decimal places. Feasibility is checked before any zero-objective award. There is no contestant-supplied objective trusted without validation.

## Shared parsing and resource choices

For integer/token formats (6, 15, 22, 112, 213, 225), ASCII whitespace separates tokens; line breaks and blank separator lines are not enforced. All required tokens must appear and extra non-whitespace tokens reject the entire output. Integers use decimal digits with an optional sign, at most 32 characters, checked for overflow and field bounds. Real numbers use decimal/scientific notation, at most 128 characters; NaN, infinity, hexadecimal notation, and range errors are rejected. These lexical limits exclude gratuitously padded numeric tokens.

Token-format outputs are capped at 64 MiB, comfortably above compact maximum-size legal constructions. Excessive whitespace or redundant numeric formatting can therefore cause rejection. Formats with semantic lines use the problem-specific rules below. LF and CRLF are accepted; a final newline is optional. Read/parse failures and exceptions produce zero points. The supplied inputs and generated reference files are trusted inputs, but their basic sizes and syntax are also checked.

## 6 — World Map

The output follows the **sample-grader format**, not a simplified grid format: for each input scenario, read `P`, all `P` row lengths `Q`, then the cells. Require `1 <= P <= 240`, every `Q[i] == P`, every country present, every required adjacency present, and no forbidden adjacency. Only side-sharing cells count. Country regions need not be connected. The visually blank separator line is optional.

The objective is `K=P`. Apply the stated `60*max(0,(6-K/N)/4.5)` lower band and `60+ln(1.5*N/K)` upper band. The file score is the arithmetic mean over scenarios, since the statement does not specify another within-file aggregation. Any invalid scenario invalidates the whole file. The supplied files each contain one scenario. No reference is needed. A zero-size map is infeasible, despite the generic zero-objective scoring clause.

## 11 — Palindrome Path

Read one line, allowing an empty file as an empty move string. Except for an optional terminal LF/CRLF, whitespace is significant: spaces, additional lines, or non-`LRUD` characters reject a walk. The file is bounded at 1,000,004 bytes; the move string is bounded at 1,000,000 characters. Require literal character-palindrome symmetry, simulate wall/out-of-bounds moves as staying put, count the start as visited, and verify both full coverage and the endpoint.

For `-1`, flood-fill the blank cells from the start; award 100 only if some blank cell is unreachable. On the **supplied inputs**, this completely settles impossibility: cases 7, 9, and 10 are disconnected, and explicit feasible palindrome witnesses were generated and checked for all seven connected cases. These witnesses are in `tests/palindrome_witnesses/`; `support/palindrome_witness.cpp` reproduces them. The checker does not attempt a general search for a connected maze with no walk under the length limit. No such supplied case exists.

Use `B=12*b*max(n,m)` and the stated length formula. A feasible empty walk earns 100. No grading reference is needed.

## 15 — Prefix/suffix block exchange

Read exactly `m` operations with `0 <= m <= 4*n`; validate positive prefix and suffix lengths and a nonempty middle. Simulate `[prefix,middle,suffix] -> [suffix,middle,prefix]` exactly.

For `n>=4`, the target is the identity permutation. For `n=3`, the only possible operation swaps the two endpoints, so the target is the lexicographically smaller of the original permutation and its endpoint swap; blindly requiring sorted order would reject some valid cases. The objective is the declared and executed operation count. The lower band is `60*max(0,(4*n-m)/(2*n-1))`, with reference `2*n+1`. A zero-operation answer earns 100 only when it already equals the target. No reference file is needed. All supplied `n=1000` cases were sorted by independent constructions within `4*n` operations.

## 22 — Tree decomposition

Reconstruct every original tree edge and the ring connecting the degree-one vertices in increasing numeric order, including the closing ring edge. Verify `1 <= K <= 4*N`, bags of size at most four, valid original vertex labels, all road endpoints co-occurring in a bag, a genuine output tree, and nonempty connected occurrence sets for every original vertex.

Bags are sets: duplicate elements reject a bag. Empty bags are permitted because the statement only imposes an upper bound on size. Duplicate tree edges, self-loops, and cycles reject the output. On an output tree, an occurrence set is connected exactly when the number of tree edges whose two bags contain that vertex equals its occurrence count minus one; the checker uses this exact criterion. Edge coverage is checked with sorted integer keys, not probabilistic hashing.

Use objective `K`, reference `3*N`, and the stated lower band. No reference file is needed. Tests include all supplied 100,000-vertex instances and a 400,000-bag legal output.

## 23 — A=B

**Underspecified input generation:** the statement supplies `Tid` but neither the original generator nor its seed semantics or number of generated strings. Recovering the original hidden test sets is impossible from these files. This package defines and stores a reproducible replacement suite in `checkers/23/ref/<case>.ref`. Each reference begins with `Tid` and the subcase count, followed by `input_string expected_answer` pairs. A missing or mismatched reference rejects the file.

Each supplied seed has 56 strings: 20 fixed small cases and 36 generated cases. The latter use total lengths 5, 7, 10, 16, 24, 40, 64, 96, 160, 256, 512, and 1000, with an embedded positive pattern, a separately generated pattern, and a periodic negative pattern at each length. Answers are computed with exact substring search. The explicitly implemented SplitMix64 generator, modulo selection, and suite construction are in `support/generate_references.py`; no Python-random version or external service is involved. This is a deliberate interpretation of a missing specification, **not a claim to reproduce the unavailable original generator**.

The program has at most 1000 instruction lines, exactly one `=` per line, and no blank lines or spaces. Only ASCII alphanumerics may appear in operands. Empty left and right operands are permitted. `(return)` is recognized only immediately after `=` and is excluded from the right operand's maximum length of three. Both operands have length at most three. The output file limit is 32,000 bytes. Illustrative examples that violate the explicit language restrictions receive no exemption.

Execution always chooses the earliest applicable instruction and its leftmost occurrence. Empty left operands match at the beginning. Ordinary rewriting restarts at the top; return instructions replace the entire string and halt, and count as one execution. With no applicable instruction, the unchanged current string is the result. Check the `2*max(2*L*L,50)` execution limit and `4*L+20` string-length limit using the initial input length. An applicable identity rewrite is an infinite loop and rejects immediately. Match maintenance is incremental, with exact ordered occurrences rather than hashes.

Any incorrect answer or resource-limit violation on a subcase zeros the entire file, following the requirement that the program be correct on every generated string. Otherwise compute the stated execution score separately for each subcase and average. Cross-file correctness cannot be enforced inside a single checker call; the environment averages file scores as requested.

**Remaining resource limitation:** an eight-second interpreter CPU guard returns zero if exhausted, even if a particularly slow but otherwise legal program might eventually pass. The complete test substring program passes all 16 stored suites well within this guard. The checker is exact for the stored suites when it completes; the replacement generator and this guard are the differences to keep in mind.

## 112 — SphereSpread

Require exactly the claimed distance and `n` triples of coordinates. Check each squared norm `q` with `q-1 <= 1e-9*max(1,q)`, interpreting the stated absolute-or-relative sphere tolerance against the explicit squared-norm inequality. Compute all pairwise distances in long double. The claim `X` must be nonnegative and satisfy `abs(X-D) <= 1e-6*max(1,abs(X),abs(D))`, where `D` is the actual minimum distance. This is the specified absolute-or-relative comparison. Use the **validated claim** `X` for scoring, as the scoring section explicitly requests. Coincident points are feasible and a zero claim earns zero.

The statement does not provide stored reference distances. References here are achieved constructive baselines, not purported optima or upper bounds. For each `n`, enumerate the face-centered cubic lattice `(i,j,k)` with `i+j+k` even, trying offsets `(0,0,0)`, `(0.5,0.5,0.5)`, `(0.5,0.5,0)`, and `(0.25,0.25,0.25)`. Select the `n` points nearest the origin with deterministic lexicographic tie-breaking, scale their greatest radius to `1-1e-12`, and retain the offset with the greatest actual pairwise minimum distance. Store that positive distance in `checkers/112/ref/<case>.ref`. The complete enumeration and distance calculation are in `support/generate_references.py`; all resulting placement witnesses were checked and are kept in `tests/sphere_witnesses/`.

Use `60*X/R` through 60 points and `min(100,60+ln(X/R))` above it. A missing, malformed, or nonpositive reference rejects the file.

## 145 — Number Loop Construction

Require exactly twelve lines of twelve characters with every template blank preserved as an ASCII space. Trailing spaces are significant. Allow a final line terminator, but no extra empty line. A leading BOM, tabs, extra characters, or a disallowed digit rejects the output. Mode 0 allows 0–3; mode 1 allows 1–3. The file limit is 1024 bytes.

Count distinct **undirected selected-edge sets**, not oriented traversals. Enumerate grid edges under exact clue counts and degree-zero-or-two vertex constraints. Rollback connectivity detects closed cycles, and accepting a closed cycle forces all remaining edges absent; disconnected cycles and the empty selection cannot count. Possible-edge connectivity and bridge pruning eliminate branches that cannot yield one loop. Search stops after six distinct solutions, using complete edge-set keys to deduplicate witnesses across deterministic-seed search restarts. A completed exhaustive search gives the exact smaller count.

With `h` one-clues, use `u=h/56` and the stated bucket formula. In the unique bucket, use `E=56-h`, reference 44.8, the stated lower band, and the logarithmic upper band; `E=0` gets 100. No reference file is needed.

**Remaining algorithmic limitation:** exact counting is a hard constraint-search problem. Search has an eight-second CPU guard, with zero points if it expires before six witnesses or an exhaustive result. It never treats an unfinished count as an exact count or awards unproved uniqueness. Thus unusually hard valid puzzles may be underscored. This is the main imperfect checker computation in the package. All 625 independent small-board enumeration comparisons and all 100 generated satisfiable full-template stress puzzles pass with the final search; none exhausted the guard. The three cases that timed out with an earlier search order are retained in `tests/loop_stress/` and now pass.

## 210 — Fighter scheduling

Commands execute in textual order against the state at that instant. `OK` ends a frame. A successful move consumes fuel and uses that fighter's one move for that frame; failed attempts do not use it. A fighter may reload/refuel and attack before or after its move, and may attack multiple times in a frame, since only movement has an explicit per-frame count bound. No extra collision or landing restrictions are introduced.

Fuel/missile commands transfer the minimum of the nonnegative requested amount, base stock, and remaining capacity, interpreting “up to” literally. Attacks require a nonnegative count no greater than the fighter's carried missiles and an adjacent live red base; they consume exactly that count. Zero-count actions are harmless. Overkill missiles are consumed. Red bases with defense zero are initially destroyed, because cumulative received missiles are initially zero and already meet their threshold; their value is initially counted. Other red bases award their value only once. Destroyed red cells become traversable and do not become blue resupply bases.

Malformed lines, unknown commands, wrong arity, invalid IDs/directions, signed-integer overflow, negative quantities, and infeasible commands are ignored individually. Integer arguments have the same 32-character bound as other checkers. Leading/trailing line whitespace and CRLF are allowed. Lines longer than 4096 bytes are ignored. Commands before EOF execute even without a final `OK`; subsequent frames are idle. Everything following the 15,000th `OK` is ignored.

**Bound on otherwise unbounded input:** the statement supplies no command-line or byte limit inside a frame. The simulator processes at most 128 MiB and eight CPU seconds of lines, preserving the score earned by the processed prefix. A line cut by the byte budget is discarded. This keeps adversarial streams within checker limits but may ignore useful commands after an enormous padding prefix. This is an explicit resource-driven extension to the statement.

Compute `W` from all red military values and `V` from destroyed bases. If `W=0`, award zero. Otherwise retain `100*V/W` through 60 and use `min(100,60+ln(V/(0.6*W)))` above it. No reference is needed. Destroying all positive-value red bases earns approximately 60.5108256 points, not 100, under the supplied formula.

## 213 — Sequence Shift

Require `1 <= x <= n`, `0 <= m <= 230*n`, and exactly `m` interval/direction triples. Intervals are one-based, have length exactly `x`, and stay within the array; direction is exactly 0 or 1. Simulate each unit cyclic rotation and require the identity permutation afterward. A length-one segment is a legal no-op; a zero-operation answer still needs a valid `x` and a sorted input.

The scoring section's “tree operations T” is interpreted as the actual sequence-shift operation count `m`. Use reference `23*n` and the stated lower band. No reference is needed. Both supplied 1000-element cases were checked with independent length-four-shift constructions under the operation cap.

## 225 — Set merging

Require `n <= cnt_E <= 2,200,000`, exactly `cnt_E-n` merges referencing existing sets, and exactly one answer ID for each query. Require the left operand's maximum value to be strictly less than the right operand's minimum. Old sets remain available, and repeated constructions of an identical set are legal.

Verification is exact without materializing millions of bitsets: a permitted merge makes its operands disjoint in value, hence disjoint in original permutation position. Track minimum/maximum value, minimum/maximum original position, and cardinality. A query `[l,r]` is exactly satisfied iff the reported set has minimum position `l`, maximum position `r`, and cardinality `r-l+1`: it contains that many distinct positions entirely in an interval of that size. No randomized fingerprint is used.

The objective includes all original singleton sets. Use the specified `100*(1-cnt_E/2200000)` lower band and reference 880,000. The generic zero-count exception is unreachable for the legal positive `n`. No reference is needed. Independent valid constructions with roughly 1.34 million nodes pass all 20 supplied files; a 2,199,999-node positive-score construction and an over-limit declaration are also tested.

## Reproduction and verification

Only Python's standard library and the supplied C++ compiler are needed. From this working directory, with `INPUT_DIRECTORY` replaced by the supplied read-only directory:

```sh
python3 tests/build.py
python3 support/generate_references.py INPUT_DIRECTORY --witnesses tests/sphere_witnesses
python3 tests/test_checkers.py INPUT_DIRECTORY
tests/bin/test_engines
python3 tests/test_large.py INPUT_DIRECTORY
python3 tests/test_loop_stress.py
python3 tests/test_adversarial.py INPUT_DIRECTORY
```

The subprocess test harness imposes 256 MiB address space, 10 CPU seconds, and a 20-second wall timeout. It tests valid, invalid, empty, malformed, oversized, and boundary outputs, as well as missing/incorrect coverage, out-of-range IDs, extra tokens, exact score transitions, simulator ignored lines, and operation limits. The interpreter is compared against an independent literal implementation on 3000 generated programs. The loop counter is compared with independent brute-force edge enumeration on all 625 small-board clue configurations.

Final validation passed: 269 interface/score tests, 47 large-construction tests, 3000 interpreter comparisons, 625 exhaustive loop-count comparisons, 100 satisfiable full-template loop puzzles, and 11 oversized-output/flood tests. The slowest ordinary interface test took approximately 0.27 seconds; the slowest full-template loop stress test took approximately 0.11 seconds. These are local measurements, not complexity guarantees.

References are required only for 23 and 112: 16 generated test-suite files and 20 achieved-distance files, respectively. All other reference arguments are ignored. No input file was modified, and no external sources or packages were used.
