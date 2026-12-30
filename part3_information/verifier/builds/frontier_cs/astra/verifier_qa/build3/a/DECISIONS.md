# Checker decisions and known limitations

All ten problems have a C++17 checker in `checkers/<id>/check.cpp`. Each directory contains its own copy of the small, identical `common.hpp`, so the specified compilation command works without files outside that directory. No web access, downloads, external libraries, or changes to the input directory were used.

## Delivery status

- **112: validation and scoring are implemented, but the exact official reference values are missing from the supplied inputs.** The complete input inventory contains only 20 statements/limit files and 111 `.in` files, with no reference outputs, including hidden files. The owner's approximate endpoint values do not determine the 20 exact references. No replacement values were invented. Install the original first reference-output value in `checkers/112/ref/<case>.ref`. Missing, malformed, non-finite, or non-positive R is a **grader error**, reported on stderr with exit status 2 and no `POINTS` line, as explicitly required by answer 15. This is not a contestant rejection. Official scoring for 112 cannot run until those files are supplied.
- **23: the interpreter and score calculation are implemented and independently tested; the test generator is a documented reconstruction, not a verified copy of the original.** The provided family description omits the RNG, precise random sampling procedure, four hand-picked pairs, enumeration ordering, and block boundaries. These were requested but not supplied. `generator.hpp` isolates the reconstruction choices below. Replace it with the original generator to guarantee the original per-file scores. No reference file is consulted.
- **145, and potentially 23: exceptionally expensive valid submissions may conservatively receive zero.** Exact loop counting is a search problem; arbitrary A=B programs can require very many executions across exhaustive blocks. Both algorithms stop after approximately 7.5 CPU seconds, print a diagnostic on stderr, and award zero rather than time out or award a partially computed score. Routine tests did not trigger this safeguard. This is an explicit imperfection, not a claim that every allowed construction can be classified in the call budget.
- The other seven checkers have no known scoring or feasibility omissions for the supplied inputs.

## Shared conventions

- The command is `<checker> <input> <output> <reference>`. Normal completion, including invalid contestant output, ends with `POINTS <x>` on stdout, with 15 significant digits and x in [0,100]. Statement references to ratio channels are converted to the requested 0–100 interface, not printed as 0–1 ratios.
- All feasibility checks precede scoring. Natural logarithms have coefficient **1**. No rounding to integer points occurs. The environment averages file scores; only problem 23 averages generated strings internally. Problem 6 also supports multiple input scenarios by averaging their scores; every supplied input has one scenario.
- Every physical reference other than 112's R is computed from input and the statement's fixed constants. Other checkers do not open the reference path.
- Token-based problems 6, 15, 22, 112, 213, and 225 accept all six ASCII whitespace characters between tokens. Line layout does not matter. Any extra non-whitespace token or character makes the output invalid.
- Integers are decimal, optionally signed, with leading zeros accepted, and are range checked before use. Integer tokens must be entire integers: `1.0`, `1x`, hexadecimal forms, and overflowing values are rejected. Reals use finite decimal/scientific notation, at most 256 bytes per token; NaN, infinity, hexadecimal floats, and malformed tokens are rejected.
- Output is streamed using a 64 KiB buffer. A **128 MiB total byte ceiling** applies to every contestant output, including whitespace and ignored command lines. An output exceeding that ceiling receives zero in its entirety if reading it is necessary; no successfully read prefix is scored. Early rejection is permitted once invalidity or a zero score is already established. This resolves owner question 12. Unlimited-size output cannot be guaranteed to fit the call budget.
- CRLF is normalized for line-based formats. A bare final CR without LF is not treated as a line ending; problem 145 can nevertheless strip it as an allowed end decoration, and problem 210 treats it as whitespace.

## 6 — World Map

- Read T from the input, then each N, M, and edge list. The output has **no scenario count**. Each answer is K, **K row lengths all equal to K**, then exactly K² colors. No blank separator line is required. `K` followed only by grid values is not the prescribed format.
- Require 1 ≤ K ≤ 240, every color 1..N to appear, and exact equality between the supplied country adjacency relation and the side adjacencies observed in the grid. Diagonals do not count. A country's cells need not form a connected region.
- Use x=K, a=1.5N, and lower band `60*max(0,(6-K/N)/4.5)`. Use `60+ln(a/K)`, capped at 100, only when the lower-band value exceeds 60. K=0 is infeasible despite the generic zero-objective scoring clause.

## 11 — Palindrome Path

- The first printed line is the sequence, including spaces and all other bytes. Only L/R/U/D move; all other bytes are no-op steps that count toward length and palindrome symmetry. This follows owner answer 13, rather than restricting the alphabet from the earlier statement paragraph. There is no trimming of the move line.
- Require an actual first line; a completely empty file is invalid, while an empty line can be a valid zero-move answer. Allow CRLF and empty lines after the first line; reject other trailing content. Enforce the 1,000,000-step bound, literal palindrome symmetry, visitation of every blank cell, and the final exit position. The start is visited initially. Blocked or out-of-bounds moves leave the position unchanged.
- `-1` is treated specially, and accepted for 100 points only if some blank cell is disconnected from the start. Connected grid mazes with wall-stay moves admit covering palindromes, so a connected maze is not an impossibility certificate. Connectivity is checked from the actual input. The supplied disconnected files are 7, 9, and 10.
- Use B=12*b*max(n,m), x=sequence byte length, a=B, and lower band `60*max(0,2-x/B)`. A valid zero-length answer gets 100; otherwise use the common logarithmic upper band.

## 15 — Three-part permutation swaps

- Require 0 ≤ m ≤ 4n and positive prefix/suffix lengths x,y with x+y<n. Simulate `[prefix|middle|suffix] -> [suffix|middle|prefix]` exactly.
- For n≥4 the required reachable lexicographic minimum is 1,2,...,n. For **n=3**, the sole operation swaps the endpoints and cannot change the middle: the target instead keeps the original middle and sorts the two endpoints. The supplied tests all have n=1000, but the small-instance distinction is implemented and tested.
- Require the final permutation to equal that target. Use a=2n+1, x=m, and lower band `60*max(0,(4n-m)/(2n-1))`; validated m=0 gets 100.

## 22 — Tree decomposition of the tree and leaf ring

- Reconstruct all original tree edges. Leaves are vertices with degree exactly one in that original tree. Add the cyclic edges between leaves in increasing label order, including the last-to-first edge. Duplicate ring edges are harmless and deduplicated.
- Require 1 ≤ K ≤ 4N. A bag may be empty. Its declared listing can contain repetitions: deduplicate them, reject out-of-range labels, and reject only when more than four **distinct** labels occur. The declared listing length is not itself limited to four.
- Require exactly K−1 valid edges forming a tree, all original/ring edges covered by some bag, every original vertex present, and connected occurrence bags for each original vertex.
- Running intersection is checked exactly: in a tree, the induced subgraph on a nonempty vertex set is connected precisely when it has `occurrences−1` edges. Count intersections of adjacent bags and compare with this identity. No probabilistic hashes are used.
- Use a=3N, x=K, and lower band `60*max(0,(5N-K)/(2N))`, with the common logarithmic upper band.

## 23 — A=B substring program

### Parsing and execution

- Every line must be an instruction. Blank lines, spaces, tabs, extra blank lines at EOF, and non-ASCII characters invalidate the program. One final newline, or normal CRLF endings, is allowed. Require 1..1000 instructions, exactly one `=`, and alphanumeric literal sides of length 0..3. Empty literal sides are permitted. The only parentheses allowed form the exact `(return)` marker at the beginning of the right side.
- Always choose the earliest applicable instruction and its leftmost match; restart at the first instruction after each replacement. An empty left side matches at position zero. A return replaces the entire state and terminates, counting as one execution. If no instruction matches, the current state is the result.
- Require the exact string `0` or `1` according to the substring predicate. Enforce E≤2C for C=max(2L²,50) and state length ≤4L+20 after every execution. A non-return rule replacing a string with itself is rejected immediately because the execution would repeat forever.
- An Aho–Corasick matcher accelerates instruction selection without changing rule priority or leftmost semantics. Independent differential tests compare it with a naive interpreter.
- Each correct string receives the stated minimizing score using x=E, a=C, lower band `60*max(0,(2C-E)/C)`. Average these only if **every** generated string passes. Any wrong answer, length breach, execution breach, or CPU-budget breach makes the entire file zero.

### Generator reconstruction — not verified official data

`Tid % 100` selects families 1..16; `Tid / 100` seeds `std::mt19937`. Draws use its standardized raw output modulo the desired range. The original RNG and draw order are unknown. Other family numbers are treated as an unsupported grader configuration; none occur in the supplied files.

1. Four chosen pairs: `(a,a)`, `(a,b)`, `(ab,b)`, `(ab,ba)` — exactly two positive answers. **The owner's actual four pairs were not provided.**
2. 100 random length-10 s strings. Choose a start uniformly among 10 positions, then a nonempty length uniformly within the remaining suffix. With probability 60%, mutate one uniformly chosen character of t to one of the other two letters. This sampling procedure is an explicit choice, not recovered original code.
3. One random length-10 string; all 100 ordered pairs of its nonempty suffixes, ordered by their lengths 1..10.
4. As above using prefixes.
5. The specified pairs `c^99a` against `c^9b` and `c^9a`.
6. The specified `c^599a` against `c^99b`, then a random 500-letter s against `s[125:375]`.
7. Families 7..16 partition all 1,192,464 ordered pairs of the 1,092 words of lengths 1..6. Words use length-first, then lexicographic a/b/c order; s is the outer index and t the inner index. Block j uses indices `[floor(total*j/10), floor(total*(j+1)/10))`. Blocks contain 119,246 or 119,247 pairs.

The family sizes and specifically given long pairs follow the owner. The underdetermined choices above can change both correctness testing and scores for specialized submissions; this checker is **imperfect until the original generator is supplied**.

## 112 — SphereSpread

- Read R from the first value of the actual reference file; later reference tokens are irrelevant. Require finite R>0 before evaluating the contestant. Missing or invalid R raises the grader failure described above. Do not derive R from n, use the approximate values in the question, or generate a substitute placement.
- Require one finite nonnegative claimed distance followed by exactly n finite coordinate triples. Points may coincide; that is feasible but has minimum distance zero.
- Apply the 1e−9 sphere tolerance to the displayed squared-norm constraint: `x²+y²+z² ≤ 1+1e−9`. Reject overflowing/non-finite norms. Calculate all pairwise Euclidean distances in long double.
- The claim matches when `abs(claim-actual) ≤ 1e−6*max(1,abs(claim),abs(actual))`, implementing the statement's absolute-or-relative distance tolerance.
- **X is the claimed distance**, not the recomputed value, after it passes that check. Use `60*X/R` when X≤R and `min(100,60+ln(X/R))` otherwise. Zero X gets zero, not 100.
- `checkers/112/ref/README.md` lists the missing per-case files. Tests use explicitly synthetic R values only to verify the formula and failure handling; these are not installed as official references.

## 145 — Number Loop Construction

- Preserve the fixed 56-clue template exactly. Read 12 rows, stripping from each end only bytes other than ASCII space and digits 0..3. Require exactly 12 characters after that operation. Never strip or pad significant spaces. A blank template row must contain 12 spaces. Internal decoration is invalid. Empty trailing lines are tolerated; other trailing content is rejected.
- Input 0 permits clues 0..3; input 1 permits only 1..3. Count the number of `1` clues exactly.
- Search the 312 Boolean grid edges with clue cardinality and vertex degree-0-or-2 constraints. Rollback connectivity detects closed cycles, rejects premature loops with other selected components, and ensures exactly one nonempty cycle. Count distinct edge sets, capped at six, not paths with different traversal directions. A grid with no solutions scores zero.
- Let u=ones/56. For c≥6 use 1+9u. For c=2..5 use 60−10c+10u. For c=1 use L=50+50u and E=56−ones: E=0 gets 100; L≤60 retains L; otherwise use `min(100,60+ln(44.8/E))`.
- The approximately 7.5-CPU-second search safeguard may reject a particularly difficult puzzle even if it is feasible. No partial count is treated as a proven uniqueness/multiplicity classification. This is the explicit remaining computational limitation for this problem.

## 210 — Fighter scheduling simulation

- Read command lines and execute successful actions immediately in output order. Tokens within a line may use arbitrary ASCII whitespace. A command must have exactly its stated number of arguments, all whole decimal integers. Unknown, malformed, extra-argument, out-of-range, and infeasible commands are ignored. Very long lines are streamed without growing memory; arbitrarily long numeric leading zeros are normalized.
- `OK` alone ends a frame and resets successful-move flags. At most 15,000 frames are permitted. Any non-whitespace after the 15,000th OK makes the **whole output** zero. An unclosed final frame within the limit executes normally. Ending earlier leaves later frames idle.
- A fighter makes at most one **successful** move per frame. Failed moves do not consume that opportunity or fuel. Bounds, carried fuel, and living red-base occupancy are checked. No collision restrictions between fighters are invented.
- Refuel/reload needs only current occupancy of a blue base; movement earlier in the frame does not prevent it. Positive requests execute only if both the full requested amount and free capacity are available. No partial transfers occur.
- Positive attacks require an adjacent living red base and the full missile count on board. Successful attacks consume the requested amount, including overkill, and award value only when defense first falls to zero or below. Attacks on destroyed bases consume nothing.
- Red bases starting with defense zero are already destroyed and passable. Their value contributes to W but **never** to earned V. Empty output therefore earns zero, including these cases. W=0 also earns zero.
- Use low score `100*V/W`; retain it through 60, then use `min(100,60+ln(V/(0.6W)))`. The output byte ceiling rejects the entire file, not just the portion after the ceiling.

## 213 — Fixed-length cyclic shifts

- Require chosen length 1≤x≤n and 0≤m≤230n, even if no operations are printed. Each interval must be in bounds, have length exactly x, and use d=0 (left by one) or d=1 (right by one).
- Simulate every rotation and require final order 1..n. A length-one interval is a legal no-op and still counts as an operation.
- T=m, a=23n, lower band `60*max(0,(230n-T)/(207n))`; validated T=0 gets 100. Use the logarithmic branch only above 60.

## 225 — Ordered set merges

- Require n≤cnt_E≤2,200,000, exactly cnt_E−n merge pairs referring only to prior sets, and exactly q final set IDs. Old sets remain available. Require `max(S_u)<min(S_v)` for every merge; reversing operands or merging a set with itself is invalid.
- Store value extrema, original-position extrema, and cardinality for each set. The strict value inequality proves the operands are disjoint. Thus size adds exactly, with no duplicate counting. For query [l,r], `min_position=l`, `max_position=r`, and `size=r-l+1` prove equality with the requested set because the input is a permutation. This is deterministic and exact, not hashing or a probabilistic fingerprint. It uses about 22 MB for the largest set-record array.
- Score the **total** cnt_E, including the initial n singleton sets. Use a=880000, lower band `100*(1-cnt_E/2200000)`, and the logarithmic upper band. cnt_E=0 cannot be feasible for the specified positive n.

## Verification and reproduction

- `python3 tests/test_checkers.py --build` compiles all ten using C++17 and runs valid, invalid, parsing, score, boundary, simulator, and malformed-byte regressions. All 11 test groups pass.
- Compile/run `tests/loop_oracle.cpp` to compare loop search against independent exhaustive edge enumeration: **3,302 puzzles passed**. This covers empty, single, multiple, and impossible-loop outcomes on small boards.
- Compile/run `tests/ab_oracle.cpp` to compare the A=B matcher against a naive interpreter: **20,000 generated programs passed**, plus generation/count checks for all 16 families.
- `python3 tests/stress.py` passed 200 additional permutation/set differential cases, maximum-size decomposition/set constructions, 20 known-feasible rectangular-loop puzzles, and parsing smoke calls on all 111 supplied inputs. The 112 smoke calls explicitly use synthetic R=1, not purported official references. Results are saved in `tests/stress-results.json`.
- `python3 tests/resource_checks.py` tests under a 256 MiB address-space limit and 9-second CPU limit. It passed a 120 MiB decorated loop row with roughly 4 MiB RSS, a 129 MiB output rejection, and 2,199,999 exact set records with roughly 25 MiB RSS. Results are in `tests/resource-results.json`.
- The palindrome impossibility rule was additionally checked by exhaustive palindrome-state/visited-mask exploration on every connected shape fitting 1×5, 2×3, and 3×3 boards; all ordered start/exit pairs were feasible.
