# Checker decisions and verification

All ten problems have a C++17 checker in `checkers/<id>/check.cpp`. Each directory is self-contained, including its own copy of `common.hpp`; problem 145 also includes `sat.hpp`. Compile with the command in the task, and pass input, contestant output, and reference paths as the three arguments. Every normal invocation, including a rejected output, ends with `POINTS <number>` on standard output.

The scoring interface uses **0–100 points**, including for statements mentioning a normalized ratio or `P/100`. The logarithm is natural, with coefficient one. Consequently many excellent constructions score only slightly above 60; this is intentional. Zero-cost exceptions apply only after feasibility checks. Scores use `long double` and are printed with twelve decimal places. No submission is compared textually with the supplied example programs.

## Scope and limitations

* **23:** The statement does not specify the seed-to-test-string generator. A documented deterministic replacement is supplied in the reference files. Its generated cases and interpreter are exact, but these cases cannot be claimed to reproduce an unspecified original generator. A 7.5-second CPU guard returns zero if a program takes too long to check.
* **145:** Solution counts are exact when classified. A bounded SAT search returns zero, with a diagnostic on stderr, if it cannot classify the puzzle within 6.5 CPU seconds or its clause/memory budgets. Such a puzzle may deserve positive points; the checker never substitutes a guessed bucket. Neither supplied puzzle nor the exhaustive small-grid tests hit this fallback.
* **210:** To handle arbitrarily large output within fixed checker limits, simulation consumes at most the first 64 MiB. Later bytes are treated as idle. A command line exceeding 4096 bytes is ignored. This can miss actions hidden after an enormous prefix, but preserves reward already earned rather than zeroing the file.
* **11:** A `-1` is accepted only when the traversable cells are disconnected. This is sufficient for every supplied input: all seven connected official mazes have independently constructed and checked palindrome witnesses of fewer than one million moves; the other three are disconnected. The checker does not solve a general length-constrained nonexistence problem for other connected mazes.

The other checkers implement their stated feasibility tests and score formulas without heuristic correctness decisions. SphereSpread uses a feasible, reproducible reference rather than claiming an optimum.

## Common parsing and resource policy

Integer-based formats are tokenized using ASCII whitespace, with optional `+` or `-` and decimal digits only. Fractional integers, overflow, embedded NULs, missing tokens, and extra non-whitespace tokens are rejected. Numeric tokens are limited to 128 bytes. Line boundaries are not significant for these formats. Arbitrary leading zeroes are accepted within the token limit.

Floating-point tokens permit decimal and scientific notation. Hexadecimal floats, NaN, infinity, conversion overflow/underflow, and trailing junk are rejected. Floating-point tolerance is used only where the statement specifies it.

Line-based formats accept LF or CRLF and an optional final newline. Their separate whitespace rules are described below. Files are bounded before allocation; exceptions yield zero. Ordinary token formats permit trailing ASCII whitespace within their file-size allowance.

| Problem | Maximum contestant-output bytes |
| --- | ---: |
| 6 | 16 MiB |
| 11 | 1,000,002 |
| 15 | 1 MiB |
| 22 | 64 MiB |
| 23 | 17,000 |
| 112 | 2 MiB |
| 145 | 168 |
| 210 | First 64 MiB processed |
| 213 | 16 MiB |
| 225 | 64 MiB |

These allowances cover ordinary representations of maximum-sized valid outputs on the supplied tests. Excessive whitespace/padding is not an unlimited resource. Checkers load no contestant code, invoke no subprocesses, use no network, and do not rely on contestant-supplied reference values.

## 6 — World Map

* Parse the sample grader's actual format: for each input scenario, `P`, then all `P` row lengths, then the cell values. Every row length must equal `P=K`, and `1 <= K <= 240`. The mentioned blank line is just optional whitespace.
* Require every country to occur and require the set of unordered adjacencies between unequal neighboring cells to equal the input edge set. Diagonal contacts do not count. Countries need not be connected.
* Compute `low=60*max(0,(6-K/N)/4.5)` and reference `a=1.5*N`; use `low` when it is at most 60, otherwise `min(100,60+ln(a/K))`. `K=0` is infeasible despite the generic scoring exception.
* If a file contains multiple scenarios, average their scores. Any malformed or infeasible scenario invalidates the file. Every supplied file has one scenario. No reference file is needed.

## 11 — Palindrome Path

* Require exactly one line containing either `-1` or zero to one million characters from `UDLR`. Spaces, extra lines, and extra characters are rejected. An empty **line** is a valid representation of a zero-length walk; an empty file is not.
* Check the palindrome character-for-character. Simulate each attempted move, including moves that stay in place at a wall or grid boundary. Count the start cell as visited, require every blank cell to be visited, and check the final position.
* Accept `-1` for disconnected blank cells and award 100. Reject it for a connected maze. See the scope note above; `tools/palindrome_witness.cpp` reproduces valid witnesses for all connected official cases.
* Use `B=12*b*max(n,m)`, `low=60*max(0,2-length/B)`, and the minimizing logarithmic branch with reference `B`. A valid empty walk earns 100. No reference file is needed.

## 15 — Prefix/Suffix Exchange

* Simulate each operation as `[suffix | middle | prefix]`, using prefix and suffix **lengths**, not endpoints. Enforce positive lengths, a nonempty middle, and `0 <= m <= 4*n`.
* For `n>=4`, the target is the identity permutation. For `n=3`, the only operation swaps the endpoints; the target is the smaller of the initial permutation and that endpoint swap. Requiring full sorting in this exceptional case would be wrong.
* Require that target after all operations; unused operations, including cancelling pairs, still count. Use `a=2*n+1` and `low=60*max(0,(4*n-m)/(2*n-1))`. A feasible zero-operation answer receives 100. No reference file is needed.

## 22 — A+B / Tree Decomposition

* Recover the original tree from the parent list and add the ring edges between all degree-one vertices in increasing numerical order, including the closing edge. Repeated undirected ring edges when there are only two leaves impose the same coverage condition twice.
* Require `1 <= K <= 4*N`, bags of size zero through four, valid original vertex numbers, and no duplicate element within a bag. Empty bags are permitted because the statement specifies subsets and only an upper size bound.
* A disjoint-set structure verifies that the `K-1` submitted edges form a tree; loops, repeated edges, and cycles are rejected. Every original vertex must occur. For a vertex appearing in `c` bags, exactly `c-1` tree edges must have that vertex in both endpoint bags. Since the submitted graph is a tree, this is an exact test that those bags induce a connected subtree.
* Enumerate at most six unordered pairs per bag, sort them, and require coverage of every original and ring edge. No hashing or probabilistic equality is used.
* Use `a=3*N` and `low=60*max(0,(5*N-K)/(2*N))`. No reference file is needed.

## 23 — A=B

* Require 1–1000 nonempty instruction lines. Each has exactly one `=`. Operands contain only ASCII letters and digits and have length at most three, including empty operands. The sole permitted reserved-character construct is `(return)` immediately after `=`; its eight characters are excluded from the RHS operand length. No spaces, blank instruction lines, comments, or instruction-count prefix are accepted.
* Execute the first applicable instruction and its leftmost occurrence, restarting rule selection from the first instruction after every replacement. An empty LHS matches at position zero. A return replaces the entire string, consumes one execution, and terminates. Falling off the program returns the current string. Duplicate LHS rules obey original program order.
* Enforce at most `2*C` executions, where `C=max(2*initial_length^2,50)`, and a current string length of at most `4*initial_length+20`. Exactly the execution limit is allowed if the result then terminates. An ordinary self-replacement is immediately rejected because it leaves a deterministic infinite loop.
* An implicit treap caches rule matches and their priorities. This implements the literal language semantics without rescanning every instruction after every edit. It has been compared against a straightforward interpreter on random mutation traces.
* Each reference file contains 1615 `sSt` cases: all 1521 pairs with each word of length 1–3, 60 seeded cases with length bounds 64/160, four length-1000 cases, and 30 overlap, repetition, boundary-match, and overlong-pattern cases. The four long cases include a positive random substring, an independent random pattern, a long near-match failure, and a long repeated match. Reference answers are recomputed using substring search.
* `tools/prepare_references.py` specifies the generator completely. The random source is SplitMix64 initialized with `Tid`; character choices use its result modulo three. All sixteen supplied seeds have reference files. Missing/empty references receive zero.
* Every subcase must terminate correctly and satisfy the limits or the file receives zero. Otherwise average the per-subcase score with `low=60*max(0,(2*C-E)/C)` and physical reference `C`. A return counts toward `E`. The 7.5-second total interpreter guard is a conservative checking limitation, not a new contestant instruction limit.

## 112 — SphereSpread

* Require a nonnegative claimed distance followed by exactly `n` triples of finite coordinates. Compute every squared norm and every pairwise squared distance using `long double`.
* Interpret the sphere tolerance on the stated inequality `x*x+y*y+z*z <= 1`: allow a squared norm up to `1+1e-9`. The absolute and relative tolerances coincide at this boundary. For the claimed distance, accept `abs(claim-actual) <= 1e-6*max(1,abs(claim),actual)`.
* Score the **claimed** distance after this validation, as specified, not a silently substituted actual distance. Coincident points are legal and a zero claim scores zero. The claim must not be negative, even within tolerance.
* Each stored reference begins with a positive feasible distance `R`, followed by its point-placement witness. The checker reads the first number as the baseline. References are generated by taking the best of a Fibonacci surface placement and four centered/offset FCC lattice subsets, scaling the nearest `n` lattice points into the unit ball. These are feasible baselines, not proven optimal packings.
* All twenty reference witnesses have been passed through the checker itself and receive 60. The generator is standard-library-only and deterministic. A missing/nonpositive/invalid reference receives zero; no fallback or arbitrary default baseline is used.
* Use `low=60*X/R`; retain it through 60 and then use `min(100,60+ln(X/R))`.

## 145 — Number Loop

* Require exactly twelve lines of exactly twelve characters. Preserve every template space, including trailing spaces. Accept only digits 0–3 in mode 0 and 1–3 in mode 1. The template has exactly 56 clue positions. A final newline is optional; additional lines are rejected.
* Model all 312 distinct grid edges as Boolean variables. Local SAT constraints enforce each vertex degree being zero or two and every clue's exact incident-edge count. A further clause forbids the empty edge set.
* Enumerate complete edge assignments. A model with multiple closed components adds valid constraints prohibiting a complete component together with selected outside edges. Those constraints still permit the component to be the sole loop. Accepted solutions are blocked by their full edge assignment, so orientation, starting vertex, and traversal order do not multiply the count.
* Stop after six different single-loop solutions; otherwise prove that no further model exists. The bundled CDCL solver has no external library dependencies. Its deterministic clause/literal guards are 150,000 clauses and 8,000,000 stored literals, in addition to the 6.5-second CPU guard. An unresolved count earns zero with a stderr diagnostic. This is the main remaining computational approximation.
* Apply the exact stated buckets for counts 0, 2, 3, 4, 5, and at least 6. In the unique bucket, use the integer deficit `E=56-number_of_ones`, `a=44.8`, and `low=50+50*number_of_ones/56`; a zero deficit receives 100. No reference file is needed.

## 210 — Fighter Scheduling

* Execute lines in their printed order. A standalone `OK` token ends a frame and resets the per-fighter movement flag. Only the first 15,000 frames are processed. Commands in an unfinished final frame execute; EOF leaves later frames idle. Additional output after the 15,000th `OK` is ignored.
* A fighter may make at most one **successful** move in a frame. A failed move does not consume fuel or its successful-move allowance. Attacks and supplies use the fighter's position at that line, so a move can precede an attack in the same frame. Multiple attacks are allowed because the statement gives no per-frame attack limit. Fighters may share cells; no collision constraint is stated.
* Fuel/missile requests transfer the minimum of the nonnegative request, remaining base supply, and remaining fighter capacity. This resolves “up to” as a clamped transfer. Attacks require a nonnegative count no larger than carried missiles and consume that exact amount, including excess missiles beyond remaining defense. A zero request is a no-op.
* Defense-zero red bases are already destroyed at initialization: cumulative received missiles initially equal zero, which meets their destruction threshold. Their value counts once, and their cell can be entered. Destroyed bases do not become supply bases.
* Invalid IDs/directions/counts, malformed or unknown commands, extra tokens, unavailable supplies/targets, and infeasible actions are ignored. They do not erase earlier reward. ASCII whitespace around tokens is accepted. Integer conversion is checked for overflow. See the bounded-prefix/line policy in the scope section.
* `W` is the sum of **all** red military values and `V` counts each destroyed base once. Use `low=100*V/W` when `W>0`; for `W=0` return zero. Above 60 use `min(100,60+ln(V/(0.6*W)))`. No reference file is needed.

## 213 — Sequence Shift

* Interpret “tree operations” in the scoring section as the submitted cyclic shifts; no tree exists in this task.
* Require one fixed segment length `1 <= x <= n` and `0 <= m <= 230*n`. Every interval is one-based, inside the permutation, and has length exactly `x`. Direction must be exactly 0 (one-step left shift) or 1 (one-step right shift).
* Simulate all shifts and require the identity permutation. Length-one shifts and cancelling operations are legal but count toward `m`. The statement omits a lower bound on `n`; the checker accepts positive `n` through 1000.
* Use `a=23*n` and `low=60*max(0,(230*n-m)/(207*n))`; a valid zero-operation solution gets 100. No reference file is needed.

## 225 — Set Construction

* Require `n <= cnt_E <= 2,200,000` and exactly `cnt_E-n` ordered merges. Both IDs must refer to existing sets, and `max(left) < min(right)` must hold. Initial singleton IDs refer to positions, not values.
* Each summary stores minimum/maximum value, minimum/maximum original position, and cardinality. Ordered value ranges ensure merged operands are disjoint, so cardinalities add exactly even when previous sets are reused. A set equals query `[l,r]` precisely when its minimum/maximum positions are `l,r` and its cardinality is `r-l+1`. Thus this check is exact without randomized fingerprints or per-node bitsets.
* Require all query answers and no extra output. Duplicate constructed sets and unused nodes are permitted and count toward the objective.
* The score objective includes the `n` initial sets. Use `low=100*(1-cnt_E/2200000)` through 60 and then `min(100,60+ln(880000/cnt_E))`. `cnt_E=0` cannot be feasible for these positive-size inputs. No reference file is needed.

## Reproduction and tests

Build and run the standard regression suite from this working directory:

```sh
python3 tools/build_checkers.py
python3 tools/test_checkers.py --resource-tests --inputs /path/to/spec_a
g++ -O2 -std=gnu++17 tools/test_engines.cpp -o build/test_engines
build/test_engines
```

To rerun the supplied contestant programs, add `--solvers /path/to/ref_A` to `test_checkers.py`. Their outputs are tested, not presumed correct. The initial full run made 593 checker calls, covering every official input, all reference witnesses, malformed/empty outputs, and constructed valid/invalid cases. No checker exceeded 0.8 seconds in that run. Later resource tests cover 2.2 million sets, 230,000 shifts, million-character walks, 65-MiB hostile outputs, numerical tolerances, and score boundaries; these calls are run with 256-MiB address-space and 10-second CPU limits.

The final regression/resource run passed 534 checks, with the slowest checker call taking approximately 0.22 seconds. The engine suite verifies 3,000 random SAT instances and incremental model enumeration against exhaustive truth tables, all 625 clue patterns on a restricted 2-by-2 loop grid against exhaustive edge enumeration, and 1,000 rewrite traces against literal string manipulation. The same suite passes with AddressSanitizer and UndefinedBehaviorSanitizer. The palindrome witness helper also produced accepted answers for every official maze (including correct impossibility outputs on the three disconnected cases).

To regenerate the 36 reference files:

```sh
python3 tools/prepare_references.py /path/to/spec_a
```

No web access, downloaded packages, or modifications to the read-only inputs were used.
