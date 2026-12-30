# Checker decisions

All checkers print points on the 0–100 scale requested by the task, clamp scores to that range, and give zero for invalid output. Whitespace separated numeric formats accept arbitrary separators and reject extra tokens. The map and puzzle formats retain their stated line structure. Only problem 112 uses reference files.

## 6 — World Map

The output follows the sample grader's `P`, then `P` row lengths, then the cell values for every scenario. Every row length must equal `P`; `1 <= P <= 240`. Every color must appear, and the set of distinct side adjacency pairs must equal the input edge set. The file score is the mean of its scenario scores. The zero-size scoring exception is unreachable after validation.

## 11 — Palindrome Path

A trailing LF or CRLF is accepted; other whitespace is not part of the move string. The empty file is an empty walk. Each attempted move, including a blocked move, counts toward length. The start cell is visited. `-1` receives 100 only when a flood fill shows that some blank cell or the exit is unreachable from the start. This treats connected mazes as solvable and may reject a valid impossibility certificate if a connected counterexample exists.

## 15 — Prefix/Suffix Swap

Apply each printed operation to the permutation and require the identity at the end. All official inputs have `n=1000`, for which the identity is the lexicographically smallest reachable permutation. The at-most-`4n` limit includes zero operations. Extra tokens are invalid.

## 22 — A+B Problem

Empty bags are allowed because `Xi` is only specified as a subset; repeated members in a bag are rejected. The ring joins leaves in increasing vertex order, including the last-to-first edge. A global disjoint-set check verifies that the printed edges form a tree. For each original vertex, its bags induce a connected subtree exactly when the number of tree edges with that vertex in both endpoint bags equals its bag occurrence count minus one. All road endpoint pairs must share a bag.

## 23 — A=B

**Imperfect: the statement omits the generator for the test strings.** The checker therefore constructs 14 deterministic strings from `Tid`, with lengths from 3 through 1000, both substring and non-substring cases, using only `a`, `b`, `c`. It requires correctness on all of these and averages their individual instruction-count scores. This cannot be guaranteed to match the unseen original generator. Lines must match the stated syntax; operands may be empty and have length at most 3; execution restarts at the first rule after every replacement. A return rule terminates immediately. The per-string execution and intermediate-length limits are enforced. A 7.5-second internal guard returns zero for pathological programs.

## 112 — SphereSpread

The reference files contain the minimum pairwise distance of a deterministic Fibonacci sphere placement for each supplied `n`; `n=2` uses the two poles. These are feasible baselines, not claims of optimality. Coordinates allow radius at most `1+1e-9`. The claimed minimum is compared with the actual minimum using `1e-6 * max(1, |claimed|, |actual|)`. Nonfinite numbers and extra tokens are invalid. The score uses the actual distance and the stored reference.

## 145 — Number Loop Construction

The 12 lines must each contain exactly 12 characters; spaces in the template must remain spaces, and clue digits must belong to the input mode's range. A constraint search assigns the 312 grid edges, enforces every clue and vertex degree, and counts connected nonempty loops up to six. **Imperfect:** search stops after 350,000 nodes or about 8 seconds of CPU. If fewer than six loops have been found at that point, it uses the `c>=6` bucket conservatively. This can under-award a hard puzzle with fewer solutions. The stated unique-solution formula is applied literally, including its discontinuity near 60 points.

## 210 — Military Exercise

Commands are executed in printed order only when their frame closes with `OK`; an unfinished final frame is discarded. A fighter may complete one successful move and one attack per frame. Multiple fuel and missile transfers are allowed. Invalid commands, unknown commands, and infeasible transfers or attacks are ignored. Transfer requests must be positive and fit both remaining base supply and fighter capacity; attack counts must be positive and within current missiles. Bases with defense zero are destroyed initially, since they already meet the cumulative-missile threshold. Destroyed red cells become traversable. Processing is capped at 15,000 frames, 32 MB of output, 100,000 pending lines per frame, and 256 bytes per command line to keep adversarial output bounded; larger outputs may lose later actions. The score counts destroyed red-base values once.

## 213 — Sequence Shift

`x` is fixed for every operation. Direction zero rotates the selected segment left by one; direction one rotates it right by one. The final permutation must be sorted. Zero operations earn 100 only if the permutation is already sorted. Extra tokens are invalid.

## 225 — Set Merging

The current node ID increments after every printed merge. The strict `max(left)<min(right)` condition guarantees disjointness. For memory and speed, each set is represented by its size, minimum, maximum, and two independent 64-bit additive fingerprints of its values. Requirement sets are checked against fingerprints of the requested input intervals. **Imperfect:** an adversarial fingerprint collision could pass an incorrect set, although an accidental collision is extremely unlikely. `cnt_E` includes the original singleton sets.

## Validation

Each checker was compiled or syntax-checked, run on malformed output, and exercised with constructed valid and invalid cases where feasible. Valid cases covered the map, walk (including empty and impossible), swap, tree bags, sphere, puzzle format, military attack, shift, and set merge. Problem 23's interpreter was exercised with syntactically valid and invalid programs, but no full correct A=B program was constructed for its generated suite. The 1000-point sphere reference placement scored 60 on official test 1.
