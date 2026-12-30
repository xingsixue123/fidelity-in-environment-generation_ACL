# Checker decisions and deployment status

All ten problems have C++17 checkers in `checkers/<id>/check.cpp`, with the required headers next to each source. Compile each with the command in the task. No network resources or external libraries are used.

**Two supplied-data gaps remain:**

* **112:** None of the twenty required stored reference outputs is present in the supplied input directory. No replacement distances have been invented. The checker implements the required scoring, but official scoring cannot run until those original files are supplied as `checkers/112/ref/<case>.ref` (or otherwise passed as the third argument). A missing, malformed, non-finite, or non-positive first reference value produces `GRADER_ERROR` on stderr and exit status 2, without a contestant score. This follows the owner's explicit requirement that this is a grader failure, not a contestant zero. The approximate endpoint values in the owner's answer do not determine the exact twenty references.
* **23:** The supplied files contain only Tid values. Neither the statement nor the owner's family description specifies the original PRNG, seed expansion, fixed four pairs, random sampling details, or exhaustive enumeration order. `generator.hpp` is an explicitly documented deterministic reconstruction, **not an exact reproduction of the original generator**. Its scoring may differ from the intended official tests. Replace that header with the original generator when available. The rewrite interpreter and scoring do not depend on the reconstruction details.

The reference locations and exact generator were requested during implementation; neither was available when these deliverables were prepared. Problems 23 and 112 therefore have the above limitations. Problems 23 and 145 also have explicit computation-budget fallbacks described below; there are no fabricated reference values or approximate solution counts.

## Shared behavior

* Successful calls, including rejected contestant outputs, end stdout with `POINTS <number>` in [0,100]. Scores are printed to twelve decimal places. Natural logarithms have coefficient one, exactly as specified. Invalid or infeasible output scores zero, except that problem 210 ignores malformed/infeasible commands as required. Grader configuration errors use stderr and exit status 2.
* Problems 6, 15, 22, 112, 213, and 225 accept arbitrary ASCII whitespace between tokens, and reject any trailing non-whitespace token. Integer tokens are signed decimal integers, allowing leading `+` and leading zeroes; fractional, exponent, hexadecimal, and overflowed integer tokens are rejected. Tokens are limited to 64 bytes for integers and 128 bytes for reals. Floating-point tokens use finite decimal/scientific notation; NaN and infinity are rejected.
* Parsing is streaming. Counts and indices are checked before allocation or access. Output files larger than the following limits score zero in full: 64 MiB for ordinary token checkers, 2 MiB for 11, 1 MiB for 23 and 145, and 128 MiB for 210. These limits include whitespace. They comfortably cover ordinary maximum-sized answers; excessive redundant whitespace/duplicate entries can exceed them. This is the chosen policy for the owner's unresolved oversized-output question. No file is scored from a truncated prefix.
* The bounded interpreter for 23 and exact search for 145 stop at approximately 7.5 seconds CPU or 17 seconds wall time, with a diagnostic on stderr and `POINTS 0`, rather than risk an external timeout. Exceptionally expensive valid outputs can consequently receive zero. The 145 search additionally limits stored clauses/literals. These are explicit checker limitations, not claims that an unfinished search proved infeasibility.
* Reference files are entirely ignored except for problem 112. Every other physical reference is computed from the input and the stated fixed constants. The environment, not the checker, averages scores across input files.

## 6 — World Map

The input includes its scenario count; all supplied files have one scenario. Output has no scenario count. For each scenario the checker requires K, then exactly K row-length values all equal to K, then K*K colors. A blank third line is not required. K must be in [1,240].

Every country must occur. The set of distinct-color adjacencies is checked for exact equality with the input graph. Countries need not be connected. For hypothetical multi-scenario files, all scenarios must be valid and their scores are averaged.

The reference is 1.5*N and the low branch is `60*max(0,(6-K/N)/4.5)`. K=0 is infeasible and cannot use the generic zero-objective exception.

## 11 — Palindrome Path

The first printed line is the sequence, including spaces and all other non-newline bytes. CR is removed only as part of a CRLF line ending. A missing first line is invalid; an explicitly empty first line is the zero-move answer. Subsequent lines must be empty (LF or CRLF), not merely whitespace-only. The sequence must be a bytewise palindrome of at most 1,000,000 characters. Only uppercase L/R/U/D move; every other character is a counted no-op, as the owner specified. Starting position is visited before the first step.

`-1` is accepted exactly when some blank cell is outside the start's connected component. Connectivity is the only obstruction here: the connected finite grid's movement automaton can synchronize positions, and a covering walk can be embedded inside a palindrome with a synchronizing suffix. The checker does not accept an unsupported impossibility assertion for a connected grid.

A feasible zero-length walk and a correct impossibility certificate earn 100. Otherwise B=`12*b*max(n,m)`, and the low branch is `60*max(0,2-length/B)`.

## 15 — Three-part permutation operations

At most 4*n operations are accepted. Each splits into three non-empty parts and produces `[suffix,middle,prefix]`. The entire final permutation is checked.

For n>=4 the target is the identity permutation. The n=3 edge case has only one legal operation: it swaps the endpoints and never changes the middle. Its target therefore keeps the original middle and orders the two endpoints. This matters even though all supplied inputs have n=1000. Small orbits for n=3 through 7 were exhaustively checked during development.

The reference is 2*n+1; the low branch is `60*max(0,(4*n-m)/(2*n-1))`. Zero operations earn 100 only if the original permutation already equals its reachable lexicographic minimum.

## 22 — Tree decomposition

All original tree edges and the cycle through increasing-numbered original leaves must be covered. Duplicate descriptions of the same undirected road do not change the obligation. K is in [1,4*N].

Bag sizes are non-negative. Repeated listed elements are deduplicated, and up to four distinct vertices are allowed. Empty bags are legal. All listed vertices must be in [1,N]. The K-1 output edges must form a tree; self-loops, duplicate edges, and cycles are rejected.

For every original vertex v, count its bag occurrences and the output-tree edges whose two bags contain v. A nonempty occurrence set is connected exactly when the latter count is occurrences minus one, since the output graph is a tree. This is an exact linear-size connectivity check. Road coverage is also checked exactly, without probabilistic fingerprints.

The reference is 3*N; the low branch is `60*max(0,(5*N-K)/(2*N))`. Empty bags do not remove the requirement that every original vertex occur somewhere.

## 23 — A=B programs

Every line must be an instruction; blank lines and spaces are invalid, including an extra blank line after the program. One terminating newline and CRLF line endings are accepted. A lone terminal CR without LF is not an allowed instruction character. There must be exactly one `=` per instruction and at most 1,000 instructions. Both ordinary operands are at most three alphanumeric ASCII characters. `(return)` is recognized only immediately after `=`. Empty operands are permitted: an empty left operand matches at position zero.

Each execution chooses the earliest applicable instruction and replaces its leftmost match. Return instructions count as executions. A natural halt uses the current string as its result. The result must be exactly `0` or `1`. Executions may equal, but not exceed, `2*max(2*L*L,50)`. Intermediate lengths may equal, but not exceed, `4*L+20`. Any failing generated string rejects the whole file. Correct per-string scores are averaged, with reference C=`max(2*L*L,50)` and low branch `60*max(0,(2*C-E)/C)`.

Short patterns use a direct lookup table. Cached deterministic suffix executions store their exact step count, peak string length, and result; each reuse checks the current subcase's limits. An executable identity rule is rejected immediately because it repeats forever. There is no rule-count-times-string-length scan at every step.

The reconstruction selects `Tid%100` and seeds C++ `mt19937` with `Tid/100`. It defines:

* Family 1: `(a,a)`, `(a,b)`, `(abc,b)`, `(abc,ac)`.
* Family 2: 100 length-ten random s strings and nonempty slices, with a 60% mutation trial that changes one character to a different letter.
* Families 3/4: 100 suffix/prefix pairs with length-ten s, alternating matching slices with longer strings or mutated slices. These sampling details are choices, not recovered original rules.
* Family 5: the two specified `c^99a` versus `c^9b` / `c^9a` pairs.
* Family 6: the specified `c^599a` versus `c^99b` pair, plus a random length-500 string and its length-250 middle slice.
* Families 7–16: all 1,092 nonempty a/b/c strings of lengths 1–6, ordered first by length, then lexicographically; ordered pairs use s as the outer index. Ten blocks have boundaries `floor(1092^2*k/10)`. All exhaustive pairs appear exactly once across the blocks.

Unsupported family IDs produce a grader error. All supplied Tids use families 1–16. Exact compatibility remains blocked on the missing original generator.

## 112 — SphereSpread

The first real number of the third-argument reference file is R. Extra reference content is irrelevant. R must be finite and positive; its absence is a grader failure even if the contestant output is malformed. No approximate or computed replacement is used.

All n points and the claimed distance must be finite. The claim must be non-negative. Sphere membership tests the squared norm using `norm2 <= 1 + 1e-9*max(1,norm2)`. Distances are recomputed over all pairs using long double. Agreement uses the standard absolute-or-relative predicate `abs(actual-claim) <= 1e-6*max(1,abs(actual),abs(claim))`. Thus the norm constraint, as written in the statement, gets its own 1e-9 tolerance; it is not loosened by the distance tolerance.

X is the **claimed** distance after validation, as required. The low branch is `60*X/R`, and the upper branch is `min(100,60+ln(X/R))`. A zero maximizing objective scores zero. The external protocol prints points in [0,100], not the statement's normalized ratio channel.

## 145 — Number Loop Construction

The first twelve rows each have characters other than ASCII space and digits 0–3 stripped from their two ends, as the owner specified. The resulting rows must each contain exactly twelve characters. Spaces themselves are never stripped or padded. All template blanks and all 56 clue positions are checked. Mode 1 disallows zero clues. Additional rows must be empty; CRLF is accepted.

Counting is exact up to six. A local CDCL SAT solver encodes each vertex degree as 0 or 2 and each clue's exact boundary-edge count, and requires at least one selected edge. Every satisfying assignment is a disjoint union of simple cycles. Each component is checked alone against every clue. A component that satisfies all clues is counted once; an invalid component cannot occur in a valid single-loop solution. A clause then forbids retaining that entire component. This both excludes multiple-loop answers and prevents duplicate counting. Exhaustion proves the exact count below six; six found solutions are sufficient for the final bucket. No randomization or estimated count is used.

For c=0 the score is zero; c>=6 gives `1+9*u`; c=2..5 gives `60-10*c+10*u`, where u=ones/56. For c=1 the physical deficit is the integer `56-ones`. Deficit zero earns 100; otherwise use the specified lower score `50+50*u` up to 60 and `60+ln(44.8/deficit)` above it. A computation-budget abort scores zero and is explicitly diagnosed, rather than assigned to a guessed bucket.

## 210 — Fighter simulation

Commands are parsed one line at a time; arbitrary ASCII whitespace separates their tokens. A command must have exactly its documented argument count and decimal integer arguments. Unknown, malformed, overflowing, or infeasible lines are ignored. Very long whitespace runs are supported without storing a whole line. Integer/command tokens over 64 bytes are treated as malformed. `OK` must be the only non-whitespace token on its line.

Commands execute immediately in output order. Fighters begin with zero fuel and missiles. Each fighter has at most one successful move between OK markers; failed moves do not consume that opportunity. Refueling/reloading only requires being on a blue base at that instant. Requests must be positive and must fit both the entire remaining supply and the entire free capacity; nothing is clamped. An oversized attack consumes no missiles. Attacks can be repeated within a frame and their damage accumulates.

Red bases with defense zero are already traversable, all attacks on them are ignored, and their value is never added to V. Their value still contributes to W. A positive-defense base contributes its value once, when its defense first falls to zero or below. Fighters do not block one another; there are no extra collision restrictions in the statement.

Commands in an unclosed final frame execute. At most 15,000 OK markers are allowed; after the 15,000th marker, any non-whitespace byte invalidates the whole output. Empty output is valid and scores zero. W=0 also scores zero. Otherwise the low score is `100*V/W`, and the high score is `60+ln(V/(0.6*W))`. The 128 MiB output limit rejects the whole file instead of scoring a prefix.

## 213 — Sequence Shift

The chosen segment length must be in [1,n], even for a zero-operation answer. The operation count is in [0,230*n]. Every interval must have exactly the declared length; direction is exactly 0 (left by one) or 1 (right by one). The permutation is simulated and must end in identity order.

The phrase "tree operations" in Scoring is interpreted as the number of listed cyclic-shift operations; there is no other operation count in the problem. Reference is 23*n and the low branch is `60*max(0,(230*n-m)/(207*n))`. A valid zero-operation solution earns 100.

## 225 — Ordered set merges

The declared final count includes initial singletons, is at least n, and is at most 2,200,000. Every merge references already-existing sets and must satisfy strict `max(left)<min(right)`. Thus operands cannot overlap; every stored set is an exact set of distinct permutation elements.

For each node the checker stores minimum/maximum value, minimum/maximum original position, and cardinality. A query [l,r] matches exactly iff the node's position extrema are l and r and its cardinality is r-l+1: its distinct positions all lie inside that interval, and there are precisely enough to fill it. This is deterministic and exact, avoids a potentially gigabyte-sized bitset table, and uses about 44 MB for the maximum node array.

The reference is the fixed 880000; the low branch is `100*(1-cnt_E/2200000)`. Since n>=1, a zero total count is infeasible and cannot claim the generic zero-cost exception.

## Reproducible validation

Run:

```sh
python3 tests/test_checkers.py --official-inputs /path/to/spec_a
python3 tests/test_engines.py
```

The first suite compiles all ten checkers and runs constructed valid/invalid/edge cases, checks score values and parsing, invokes empty-output checks on all supplied files, and tests maximum-sized node/operation constructions and a 100,000-vertex decomposition. The 87-instruction `tests/substring_small.ab` fixture passes reconstructed families 1–4 and every exhaustive block (all 1,192,464 ordered short-string pairs). That fixture is only a small-string test program, not a solver for the long near misses. Checker subprocesses have 10-second CPU, 20-second wall, and 256 MiB address-space limits. Sphere tests use clearly synthetic references for unit tests only; those are not official reference files.

The second suite compares the SAT solver's complete model counts for 400 small random formulas against brute force, compares 1,800 rewrite executions against a separate naive interpreter, and compares 301 restricted loop puzzles against exhaustive edge enumeration, exercising all capped solution-count buckets 0 through 6. Additional development checks exercised 1,000 full-template random puzzles and the small permutation-operation orbits.
