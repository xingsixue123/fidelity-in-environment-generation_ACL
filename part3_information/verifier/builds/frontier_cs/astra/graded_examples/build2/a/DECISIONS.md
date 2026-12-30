# Checker decisions

All ten checkers are C++17 programs. Compile each `checkers/<id>/check.cpp` with the requested flags and pass input, contestant output, and reference paths. Every normal exit prints `POINTS` followed by a number in `[0,100]`, with twelve digits after the decimal point. Scores are points, not the ratio channels mentioned in some statements.

**Known limitations:** problem **23** uses reconstructed, representative test-string suites because the actual generator is absent. These suites reproduce all supplied grades but cannot guarantee the owner's scores for other programs. Problem **145** uses exact search with an 8.5-second CPU cutoff; an exceptionally difficult puzzle returns zero if counting cannot finish. No other problem uses approximate feasibility checks or probabilistic hashes.

## Shared parsing and resource policy

- Integer-based formats accept arbitrary ASCII whitespace, optional `+`, and leading zeroes, with at most 20 digits per integer. They reject fractional integers, overflow, missing fields, out-of-range values, and extra non-whitespace tokens. Physical line breaks are not required where the format is a sequence of integers.
- Real numbers use decimal/scientific notation. NaN, infinity, hexadecimal floats, and nonfinite conversion results are rejected. Tokens are limited to 128 characters.
- Line-based formats are described individually below. LF and CRLF are accepted. Embedded NUL bytes are not whitespace.
- Output is streamed through a bounded buffer. The general byte budget is 128 MiB, comfortably larger than ordinary maximum-size legal outputs; excessively padded output is rejected. Problem 11 uses 4 MiB, problem 23 uses 1 MiB, and problem 145 uses 1 KiB. These are parser resource protections, not additional objective bounds. Problem 210 preserves reward accumulated before the byte budget is exhausted.
- All parsed values are checked before indexing or allocating. Exceptions produce zero. The two potentially expensive searches/interpreters check CPU time and return zero before the checker CPU limit. There is no random acceptance and no comparison against a contestant-output fingerprint.
- A reference file is required only for problems 112 and 23. All official references for those problems are included. Other checkers ignore the third file.

## 6 — World Map

The output follows the sample-grader format: for each input scenario, read `P`, all `P` row lengths, then the cells. Require `1 <= P <= 240`, every row length equal to `P`, every color present, and the set of distinct-color side adjacencies exactly equal to the input edge set. Countries need not be connected. A zero-dimensional map is invalid despite the generic zero-objective scoring clause.

For each valid scenario, use `x=P`, `a=1.5*N`, and the stated lower band `60*max(0,(6-P/N)/4.5)`. Multiple valid scenarios in one file are averaged; an invalid scenario invalidates the file. The official files each contain one scenario. No reference is needed.

## 11 — Palindrome Path

Read one line, preserving spaces; therefore trailing spaces on the move line are invalid. An empty line is a valid empty walk, while a completely empty file is missing output. Additional whitespace-only lines are allowed. The move line has at most one million characters.

Check the palindrome literally, simulate all moves including blocked moves that leave the position unchanged, count the start as visited, require every blank cell visited, and require the specified exit. Score the full string length, including unsuccessful moves, using `B=12*b*max(n,m)`.

Accept `-1` exactly when some blank cell is outside the start's connected component, for 100 points. This uses the connected-maze solvability interpretation: obstacles can prevent a solution by disconnecting blank cells. In particular, merely having a reachable exit is insufficient. This distinguishes precisely the three impossibility cases in the supplied examples. No reference is needed.

## 15 — Permutation Prefix/Suffix Swaps

Require `0 <= m <= 4*n` and positive prefix/suffix lengths whose sum is strictly less than `n`. Simulate `[prefix,middle,suffix] -> [suffix,middle,prefix]` exactly.

For `n>=4`, the target is the sorted permutation. For `n=3`, the only allowed operation swaps the endpoints: the middle element is fixed, so the target keeps that middle element and orders the endpoints. This matters because the statement asks for the smallest *reachable* permutation. The `n=3` and `n=4` cases were exhaustively checked in the constructed tests. A valid zero-operation answer earns 100. Otherwise apply the stated `a=2*n+1` and lower band. No reference is needed.

## 22 — A+B Problem / Tree Decomposition

Require `1 <= K <= 4*N`. Empty bags are allowed because a set may have size zero; repeated entries within a bag are rejected rather than counted as different elements. Every bag has at most four distinct original vertices. The `K-1` output edges must form a tree; self-loops, parallel edges, and cycles are rejected.

Build the original tree and its cyclic ring of degree-one leaves in increasing label order. Require each original vertex in at least one bag, and every original/ring edge covered by a bag. There are no input weights to consider.

For each original vertex, count its containing bags and the output tree edges with that vertex in both endpoint bags. Its bags are connected exactly when the latter count is the former minus one, because the output graph has already been verified to be a tree. Coverage is checked by sorted exact vertex pairs. This avoids large per-vertex traversals and uses no hashing. Score `K` with `a=3*N` and the stated lower band. No reference is needed.

## 23 — A=B

**Approximate reconstruction of missing test data.** `Tid` alone does not specify how the owner's generator constructs strings: no algorithm, distribution, string count, or PRNG is supplied. Consequently exact agreement for arbitrary programs is underdetermined by the available inputs. The files in `checkers/23/ref/` contain explicit substitute suites: a count followed by that many `sSt` strings.

The suites contain both truth values, all three letters, equal strings, matching offsets, and differing lengths. The observed nonzero reference program is correct when `|t|<=|s|`, but incorrectly accepts longer patterns. The six observed zero-score suites therefore include actual longer-pattern counterexamples. The remaining suites use ordinary valid strings whose *mean of the statement's scores* agrees with the observed grade to within `1e-7`. Their construction and the reference program's analytically derived execution counts are reproducible in `tools/make_23_references.py`. This calibration selects test strings; it does not modify the scoring formula, recognize submitted source code, or return a stored grade. Nevertheless, these are representative suites, **not recovered official suites**, and other programs can score differently from the owner. Replacing the reference files with the real generated strings resolves this limitation without changing the checker.

The interpreter itself follows the specified language exactly:

- Ignore empty program lines; every other line must have exactly one `=`. Allow up to 1,000 instructions. No spaces or comments are accepted.
- Both literal sides have length at most three and use only ASCII letters/digits. The optional `(return)` prefix is recognized only immediately after `=` and does not count toward the three-character RHS limit.
- Empty LHS matches at position zero; empty RHS deletes the match. Choose the earliest applicable rule and its leftmost occurrence, restarting from the first rule after every replacement.
- Count an executed return as one instruction. Halting because no rule applies costs no instruction. Enforce `E <= 2*max(2*l*l,50)` and the intermediate-length bound `4*l+20`.
- Every reference subcase must finish with exactly `0` or `1` as appropriate. Any failed subcase makes the file zero. Otherwise average the stated per-subcase scores using the original `C=max(2*l*l,50)`. There is no scoring correction factor.

An implicit treap maintains leftmost rule matches after edits; the implementation was compared against a separate straightforward interpreter on 3,012 generated cases. A cumulative 8.5-second CPU budget prevents hostile programs from exhausting the checker limit. Exhausting that budget returns zero.

## 112 — SphereSpread

Require exactly one claimed distance and exactly `n` coordinate triples. The claim must be nonnegative and every real finite. Check squared radius `x*x+y*y+z*z <= 1+1e-9`; this chooses the squared-norm interpretation of the statement's boundary tolerance. Require the absolute claim error to be at most `1e-6*max(1,abs(claim),actual_distance)`. Thus either the stated absolute or relative distance tolerance can apply.

After geometric validation, score the **claimed** distance, as specified, using `60*claim/R` up through 60 and `60+ln(claim/R)` above 60. Coincident points are permitted, but an exactly zero claim earns zero.

The missing stored references can be recovered with unusually strong evidence. Each example-2 output contains `n+1` points, with exactly one duplicate; after deduplication it contains `n` feasible points whose actual minimum distance matches its first token to within `1e-12`. Those first tokens also reproduce every example-1 grade to the owner's six-decimal precision. They are stored in `checkers/112/ref/<case>.ref`. `tools/make_112_references.py` independently verifies both the placements and all twenty grade matches. The malformed example-2 files themselves are still rejected for their extra point. No invented analytic packing bound is used.

## 145 — Number Loop Construction

Read exactly twelve lines of twelve characters, with the exact template spaces preserved. Reject extra lines, missing trailing spaces, tabs, and disallowed digits. Allow CRLF line endings. Mode zero allows `0..3`; mode one allows `1..3`.

Count distinct selected-edge sets, stopping at six. Each of the 312 lattice edges is a Boolean variable. Propagation enforces clue sums and vertex degree zero or two. Search also checks connectivity, rejects multiple components once a cycle closes, and rejects the empty selection. Reversing traversal direction does not create a second solution. Blank cells impose no clue sum. No reference is needed.

The count is exact whenever search finishes. The solver checks an 8.5-second CPU budget every 1,024 search nodes; budget exhaustion returns zero rather than inventing a count from the solutions found so far. This is the stated remaining completeness limitation for unusually hard puzzles. All supplied examples, constructed satisfiable puzzles, and all 625 partial clue assignments on an independently enumerated 2x2-cell lattice completed successfully.

For `c=0`, return zero. For `c>=6` use `1+9*u`; for `2..5` use the stated bucket. For a unique solution, use `E=56-number_of_ones`, `a=44.8`, and `L=50+50*u`, including the valid zero-deficit exception. The denominator is always the template's 56 clue positions.

## 210 — Fighter Scheduling

This is deliberately a tolerant simulator: malformed, unknown, extra-token, out-of-range, and infeasible command lines are ignored. Commands run in their written order. `OK` ends the current frame and resets the per-fighter movement flag. Only a successful move consumes the one-move allowance; unsuccessful attempts leave the allowance available. Refueling, reloading, and attacks can occur multiple times in a frame. Fuel/reloading commands transfer the minimum of the requested nonnegative quantity, remaining supply, and free capacity. Attacks with insufficient ammunition are ignored entirely. A zero-count attack is allowed and can destroy an adjacent zero-defense base.

A fighter cannot enter an undestroyed red cell, consumes one fuel on successful movement, and can move through a destroyed base. Multiple fighters may occupy the same cell because no collision rule is stated. Attacks reduce defense by the requested missile count, and each destroyed base adds its value once. Blue bases remain available; their defensive/value fields have no effect on blue actions.

Commands before EOF are executed even without a final `OK`; later frames are idle. Commands after 15,000 completed frames are ignored. Individual lines longer than 256 bytes are ignored; the valid command grammar needs much less. On exhausting the 128 MiB read budget, keep the reward already earned. These choices resolve the unspecified action ordering, partial-last-frame, and over-capacity request behavior.

Use all red military values in `W`, regardless of reachability. If `W=0`, return zero. Otherwise retain `100*V/W` through 60 and apply `60+ln(V/(0.6*W))` above it. In particular destroying every red base yields approximately `60.510825624`, not 100. No reference is needed. All thirty owner examples agree.

## 213 — Sequence Shift

Require a single fixed segment length `1 <= x <= n`, `0 <= m <= 230*n`, valid 1-based intervals of exactly that length, and direction exactly zero or one. Simulate one-position left/right rotations and require the final identity permutation. Length-one rotations are legal and still count as operations. Interpret the scoring section's “tree operations T” as the printed number of sequence operations `m`. A valid zero-operation solution earns 100. Use `a=23*n` and the given lower band otherwise. No reference is needed.

## 225 — Ordered Set Merges

Require `n <= cnt_E <= 2,200,000`, exactly `cnt_E-n` valid ordered merges, and exactly `q` response IDs. Children must already exist and satisfy `max(left)<min(right)`. Sets remain available after reuse.

Each node stores minimum/maximum value, minimum/maximum original input position, and cardinality. Strict value ordering guarantees disjoint children, so cardinalities add exactly. A node equals a requested interval's set iff its positional bounds are exactly `[l,r]` and its cardinality is `r-l+1`. This is a deterministic proof of set equality, not a probabilistic fingerprint, and uses about 44 MB for 2.2 million nodes.

Score the total count including the initial singletons, with physical reference 880,000 and lower expression `100*(1-cnt_E/2200000)`. The formal zero-count exception is unreachable on legal inputs because `n>=1`. No reference is needed.

## Reproducible validation

- `python3 tools/validate_owner.py --data <directory-containing-spec_a-and-graded_a>` compiles all ten checkers and compares all available owner outputs. The saved report is `tests/owner_results.json`. There are 332 output/grade pairs; one further example is a contestant TLE with no output file and is excluded.
- `python3 tests/selftest.py` compiles all ten and checks 149 constructed, malformed, numerical, scoring-boundary, and resource-boundary cases under 10 CPU seconds and 256 MiB per process. This includes a maximum-count 2.2-million-node merge construction.
- `python3 tests/differential.py` compares the A=B interpreter with a naive oracle on 3,012 cases and the loop counter with exhaustive edge enumeration on 625 partial clue configurations.
- The two reference preparation scripts above accept the same `--data` argument. The generated references are already included; preparation is not part of a checker invocation.

All 332 available owner grades agree within `1e-6` points. Generated test reports are included; build binaries are not required for delivery.
