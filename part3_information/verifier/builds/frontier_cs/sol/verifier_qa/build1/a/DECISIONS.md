# Checker decisions

All checkers print points on the 0–100 scale. Token based answers accept any whitespace between tokens and reject extra non-whitespace tokens. Invalid answers score zero. Output size limits are used to bound work on adversarial files.

## 6 — World Map

The supplied files each contain one scenario. The answer requires `K`, then `K` row lengths equal to `K`, then exactly `K²` colors. The blank line shown in the sample grader is optional. Every color must occur; the set of unlike side adjacencies must equal the input edge set. The score uses `1.5N` and the stated lower band. A zero-size map is infeasible.

## 11 — Palindrome Path

Only the first output line is the move string; CRLF and later blank lines are accepted. Other bytes on that line are no-op moves and count toward length. The start counts as visited. `-1` is accepted when some blank cell is unreachable from the start. This uses the assumption that a connected blank-cell graph admits a palindrome walk to any blank exit; this was checked on small paths and the supplied disconnected example, but not formally proved here. The length cap is inclusive.

## 15 — Prefix/suffix swap

Operations are applied literally and `m≤4n` is enforced. For `n≥4`, the required lexicographic target is the identity permutation; the operations generate all permutations (verified by exhaustive state search for `n=4,5,6`). For `n=3`, only the first and last positions can be swapped, so the smaller of those two reachable permutations is the target. Zero operations on an already optimal input earn 100.

## 22 — A+B Problem

Empty bags are permitted. Repeated entries in a bag are deduplicated; the four-element bound applies after deduplication. Original tree edges and consecutive-leaf ring edges must each appear together in a bag. A DSU checks that the constructed graph is a tree. For each original vertex, its bag occurrences induce a connected subtree exactly when the number of constructed edges whose endpoints both contain it equals occurrences minus one.

## 23 — A=B

Every instruction line must be valid ASCII syntax with no spaces or blank lines. One terminal newline and CRLF are accepted. Empty left or right strings are allowed. The interpreter always selects the first executable instruction, replaces its leftmost occurrence, and checks both execution and string-length caps. A failure on any generated string zeros the file; otherwise per-string points are averaged. A 9-second CPU guard returns zero before the checker call times out on pathological programs.

**Limitation:** The owner specified the family shapes and `Tid` partition, but the exact hand-picked pairs and random-number generator were not provided in the read-only files. The checker implements the stated 16 families: hand-picked, random slice, suffix, prefix, two periodic families, and ten equal blocks of ordered `a/b/c` strings of lengths 1–6. The four hand-picked pairs and seeded random strings are representative reconstructions, so scores for programs that behave differently only on those particular strings may differ from the intended hidden generator. The exhaustive blocks are deterministic and complete under the stated block partition.

## 112 — SphereSpread

The first token of each stored `.ref` file is read as `R`; a missing or non-positive `R` exits as a grader error. The claimed distance `X` is scored after checking every point and recomputing the minimum pairwise distance. Absolute or relative tolerances are `1e-9` for sphere radius and `1e-6` for the claimed distance. Non-finite values are invalid.

**Reference limitation:** No reference outputs were present in the supplied input directory. The provided per-case `.ref` files use a smooth interpolation `R(n)=3.2611785021650466/sqrt(n)+2.072480767820964/n`, matching the owner's stated endpoint values `R(1000)=0.1052` and `R(123)=0.3109`. Intermediate values are estimates rather than the unavailable original stored values.

## 145 — Number Loop Construction

The 12 rows must each have exactly 12 characters after removing only invalid characters at their ends. Trailing spaces within a row remain significant; CRLF is accepted. Later empty lines are allowed. The loop solver imposes clue sums, vertex degree 0 or 2, and exactly one nonempty cycle. It stops after six solutions, enough for scoring classification. The unique-solution score uses the stated deficit `E=56−number_of_ones` and reference `44.8`.

**Search limitation:** The backtracking solver has a 4.8-million-node cap to stay within the checker limit; reaching it returns zero. Thus an unusually difficult valid puzzle can be under-scored. The all-zero format example and an all-one grid were tested; the latter was confirmed to have at least six loops and scores 10.

## 210 — Fighter Scheduling

Commands execute immediately in output order. A fighter may make one successful move per frame; failed moves do not spend this allowance. Reloading and refuelling require only that the fighter currently be on a blue base. Oversized or non-positive requests are ignored in full, as are attacks exceeding carried missiles. Defense-zero red bases start destroyed, allow movement through their cells, and never add to `V`; their value remains in `W`. An unclosed final frame executes. Any non-whitespace after the 15000th `OK` invalidates the output. Malformed action lines are ignored. Files over 64 MB receive zero; this is the chosen policy for excessive output.

## 213 — Sequence Shift

The segment length is fixed throughout and must be between 1 and `n`, including when `T=0`. Each operation uses its stated interval and direction. The sequence must finish sorted; `T≤230n`. A valid zero-operation answer earns 100.

## 225 — Set construction

Initial set IDs correspond to permutation positions. Merge operands must be older IDs with `max(S_u)<min(S_v)`. The exact node-count cap is 2,200,000, including initial singletons. Requirement sets are checked by size and two independent deterministic 64-bit additive fingerprints of their elements against prefix fingerprints of the requested index interval. This avoids more than a gigabyte of bitsets and has negligible collision probability, though it is probabilistic rather than a mathematical proof of set equality.

## Validation

Each checker was compiled or syntax checked and run on an empty official-case output. Constructed valid and invalid outputs were exercised for every problem, including syntax and extra-token failures, a valid A=B program for the periodic family, duplicate bag entries, a defense-zero simulation, and the Number Loop all-one case. The 2.2-million-node set-construction output was also run to check resource usage.
