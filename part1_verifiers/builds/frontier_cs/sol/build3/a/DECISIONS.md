# Checker decisions

All checkers print points on the 0–100 scale; the runner computes the mean across input files. Unless noted below, malformed output, missing data, extra tokens, and violated hard limits receive zero. C++ checkers use streaming integer readers and output size guards; Python checkers bound their input reads. Floating point scores are printed without rounding to integral points.

## 6 — World Map

The sample grader's serialized array format is used: `P`, then `P` row lengths, then the row values. Each row length must equal `P`. All supplied scenarios in one file must be valid; their point values are averaged. A missing or extra adjacency is invalid. Color regions need not be connected, as stated.

## 11 — Palindrome Path (**imperfect: conservative impossibility check**)

The only accepted impossibility certificate is `-1` when at least one blank cell is unreachable from the start in the ordinary four-neighbor graph. This is a sufficient certificate on these tests; proving impossibility for a connected maze was not implemented. Empty output represents the empty move string. Exactly one final LF or CRLF is allowed; other whitespace is invalid. Invalid moves are still executed as stays, as specified. The start cell counts as visited.

## 15 — Permutation operations

For `n >= 4`, the lexicographically smallest reachable permutation is `1..n`; for `n = 3`, only swapping the two endpoints is possible, so the middle value stays fixed and the endpoints are sorted. Every operation is simulated before scoring. Exactly `m` operation pairs are required.

## 22 — Tree decomposition

The original roads are parent-child edges plus the cycle through increasing leaf labels. With exactly two leaves, both directed outer-ring constructions have the same unordered endpoint pair; one covered pair satisfies both. Bags may be empty but every original vertex must occur. A new-tree edge set is validated by DSU. In a tree, occurrences of original vertex `j` induce a connected subtree exactly when the number of new-tree edges joining two bags containing `j` equals its occurrence count minus one. This provides a linear check. `K=0` is outside the output format, so the score's zero-objective exception is unreachable.

## 23 — A=B (**imperfect: hidden generator unavailable**)

The statement does not specify how `Tid` generates the checker strings. This checker uses a deterministic suite of 20 strings per `Tid`: ten fixed boundary/overlap cases and ten pseudorandom cases seeded from `Tid`, including long strings and both positive and negative examples. This cannot reproduce the missing official generator. All 20 executions must return the right answer and obey the per-string execution and string-length limits; otherwise the file earns zero. Valid executions are scored per string and averaged. A rule has exactly one `=`, a literal optional `(return)` prefix on the right, and at most three alphanumeric characters on either side. Empty sides are allowed. Execution restarts at the first rule after every replacement. The checker stops after seven seconds of its own wall time and returns zero if the interpreter has not completed.

## 112 — SphereSpread

`ref/<case>.ref` stores a positive minimum distance obtained from a deterministic golden-angle spherical placement for that case's `n`. The value is computed using all point pairs. Coordinates are accepted up to radius `1+1e-9`; the claimed distance must be within `1e-6 * max(1, |claimed|, actual)` of the actual minimum. NaN and infinity are invalid. Scoring uses the claimed value as `X`, after this consistency check. These references are constructive baselines, not proven optima.

## 145 — Number Loop (**imperfect: bounded solution search**)

The 12 lines must each have exactly 12 characters, including trailing spaces; one CR before LF is accepted. The clue mask is exact. A depth-first constraint solver assigns grid edges, propagates clue counts and vertex degrees, detects completed loops, and stops after six solutions because larger counts share one bucket. It returns zero if the search exceeds seven seconds; consequently a difficult feasible puzzle may be underscored. A complete solution is counted only when its selected edges form one nonempty loop. The special `E=0` award applies only after uniqueness is proved.

## 210 — Fighter scheduling

Commands are processed in written order within each completed `OK` frame. A fighter can make at most one successful move per frame. Attacks may be issued multiple times because no per-frame attack limit is stated. Fuel and missile transfers are atomic: a command exceeding available supply or remaining capacity is ignored. A red base with defense zero is destroyed initially and contributes its value. Invalid commands are ignored, as the scoring section requires; an incomplete final frame is idle. At most 15,000 frames, 20,000 pending lines per frame, and the first 100 MB of output are simulated. Individual lines over 4,095 bytes are ignored. These limits are defensive because the statement gives no output-byte limit.

## 213 — Sequence Shift

The chosen length can be `1` even though that makes each operation a no-op. Every listed shift is simulated. A valid zero-operation sorted sequence earns 100. Direction `0` shifts left, `1` shifts right.

## 225 — Set merges

Each initial singleton has the ID of its input position. Every merge must use earlier IDs and satisfy `max(S_u) < min(S_v)`. Nodes store cardinality, minimum, maximum, and two independently salted 64-bit additive fingerprints. Each requested position interval is compared with prefix fingerprints and cardinality. This is probabilistic equality checking: a false acceptance would require a collision in both independent 64-bit fingerprints. Salts are regenerated for each call. Keeping full 4,096-bit sets for 2.2 million nodes would exceed the 256 MB checker limit. `cnt_E=0` cannot occur because `n>=1`.

## Verification

Every checker was compiled or syntax checked and run on malformed output. Constructed valid outputs exercised 6, 11, 15, 22, 112, 145, 210, 213, and 225, including a two-leaf ring for 22 and a 1,000-point sphere reference. The A=B interpreter was exercised with malformed and incorrect programs; no general correct A=B program was constructed. Problems 11, 23, and 145 have the explicit completeness limitations above.
