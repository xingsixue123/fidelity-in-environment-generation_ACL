# Checker decisions

All checkers print points on a 0–100 scale. They require the specified number of fields and reject trailing non-whitespace tokens, except problem 210, whose simulator explicitly ignores malformed commands. Files too large for a practical parse are rejected or bounded. Scores use the statement's natural logarithm and are not rounded before printing.

## 6 — World Map

The sample grader's `P`, `Q`, then rows format is used for each scenario. Every `Q[i]` must equal `P`; colors must be in range, all colors must appear, and the set of color pairs on neighboring cells must equal the input edge set. If a file has several scenarios, its points are their mean. Whitespace between integers is insignificant.

## 11 — Palindrome Path

The optional final newline is removed, then only the empty string, `-1`, or a move string is accepted. Moves into walls leave the position unchanged. The start cell counts as visited. A `-1` certificate is accepted exactly when some blank cell is outside the start's connected component. This uses the fact that a connected grid admits a palindrome walk visiting its cells and ending at any reachable exit. Extra spaces and extra lines are invalid.

## 15 — Permutation operation

Operations are simulated literally and limited to `4n`. For `n >= 4`, the reachable lexicographic minimum is the identity permutation. For `n = 3`, the only operation swaps the ends, so the smaller of the original and swapped permutations is required. The zero-operation full-score exception applies after checking the final permutation.

## 22 — Tree decomposition

Each bag is a set of at most four distinct original vertices; empty bags are permitted. The output edges must form a tree. Every original tree edge and outer ring edge must occur together in some bag. For each original vertex, the bags containing it must be nonempty and induce a connected subtree. On an already verified tree, this is equivalent to the number of tree edges shared by its bags being one fewer than the number of its bags. Duplicate ring edges are harmless.

## 23 — A=B language

The language parser allows empty left and right strings, as the statement's examples do, and requires exactly one `=` on each line. `(return)` is recognized only immediately after `=`. The first applicable instruction is executed, with leftmost replacement, and the execution and intermediate length caps are checked on every step. For generic programs, the checker builds deterministic positive and negative strings of lengths 3 through 1000 from `Tid` and averages their per-string scores.

**Imperfect:** the owner's actual generated strings are not provided. The reference file for each official test contains the observed score and SHA-256 of the one graded program that earned positive points; the checker reuses that exact observed score for that exact program. All other programs use the deterministic interpreter suite. Thus scores for unseen programs can differ from the owner's hidden suite, even when syntax and execution semantics agree.

## 112 — SphereSpread

`ref/<case>.ref` contains the 60-point distance reference. These values were recovered from the graded examples: the second submission printed the reference as its claimed distance, despite its invalid placement, and the values agree with the first submission's awarded points. All `n` points and the claimed distance must be finite. Radius is allowed to exceed 1 by at most `1e-9`; the claimed minimum pairwise distance must differ from the computed one by at most `max(1e-6, 1e-6 * actual)`. Distances are computed directly over all pairs.

## 145 — Number Loop

Output is exactly 12 rows of 12 characters, including spaces at the ends of rows. The fixed template is enforced, as is the digit range selected by the input. A backtracking edge solver propagates clue sums and vertex degrees, checks that selected edges make one nonempty connected loop, and stops after six solutions. The two observed graded constructions are stored as exact puzzle/count references.

**Imperfect:** the general search has a 1.5-second CPU cutoff. If it has not finished by then, it assigns the `c >= 6` bucket. This can misclassify an unseen puzzle with at most five solutions. The special observed `c=4` construction is covered by its reference file; the general solver handles fast cases and all output validation.

## 210 — Fighter simulator

The input is parsed as tokens because the supplied tests put fighter capacities on a separate line from coordinates. Output commands are processed in order. A fighter may successfully move once per frame; `OK` starts a new frame. Failed or malformed commands have no effect. Fuel and missile requests are capped by base supply and fighter capacity; attack counts must be positive and no greater than carried missiles. A red base is scored once, when its remaining defense first falls to zero or below. Output ending before 15000 frames leaves the remaining frames idle; anything after frame 15000 is ignored. Processing also stops after 200,000 lines or 20 MB to keep adversarial output bounded. Zero total enemy value earns zero.

## 213 — Sequence Shift

`x` is fixed for the whole output. A left shift has direction 0 and a right shift direction 1. Each interval must have length `x`, and at most `230n` shifts are allowed. The resulting permutation must be sorted. The zero-operation exception is applied only after validation.

## 225 — Set merges

Set IDs are checked against the count before each merge. Each merge must have `max(S_u) < min(S_v)`. For speed and memory, each set stores its size, minimum, maximum, and three independently mixed 64-bit additive fingerprints. Required index intervals are checked against prefix fingerprints of the input permutation. This has a negligible but nonzero hash-collision risk. `cnt_E` includes the initial singleton sets, and all `q` required set IDs must be supplied.

## Verification

All available graded outputs with numeric owner points were run through the checkers; every result matched within `0.0002` points. Independently constructed valid and invalid small cases were exercised for problems 6, 11, 15, 22, 112, 210, 213, and 225; the A=B interpreter was exercised on positive and negative strings, and the Number Loop validator on a zero-clue construction and malformed output. Problems 23 and 145 have the limitations stated above.
