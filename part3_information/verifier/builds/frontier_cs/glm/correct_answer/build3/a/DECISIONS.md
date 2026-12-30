# Checker decisions

## General

- Checkers use the three-file calling convention and always finish with `POINTS <x>`, where `0 <= x <= 100`.
- Unless a problem is line-oriented, output is parsed as whitespace-separated tokens. Extra non-whitespace output is rejected.
- A failed parse, out-of-range value, malformed command/instruction, infeasible construction, or violation of a stated hard limit scores 0.
- Reference files are used only where a precomputed target is useful: problem 112 stores the 60-point reference distance as the first number, and problem 15 stores the target permutation. Other checkers derive everything from the input/output pair.

## 11 — Palindrome Path

- Output is line-oriented: the first line must be either `-1` or a move string of `L/R/U/D`; extra non-whitespace output is invalid.
- A move string must be a palindrome and have length at most `10^6`.
- Moves are simulated with blocked/boundary moves leaving the fighter in place. The final cell must be the exit and every `1` cell must have been visited.
- `-1` is accepted when all blank cells are connected and the exit is reachable from the start. This is the necessary-condition certificate used by the supplied outputs; the checker does not attempt to prove that no palindrome walk exists.

## 112 — SphereSpread

- The expected output order is the claimed minimum distance followed by `n` coordinate triples.
- Coordinates must be finite and have norm at most `1 + 10^-9`.
- The actual minimum pairwise distance is computed exactly from the coordinates and must match the claimed value within the stated absolute-or-relative `10^-6` tolerance.
- The first number in `ref/<case>.ref` is the stored positive reference distance. The statement's lower/logarithmic scoring formula is then applied to `claimed / reference`.

## 15 — Three-part swap

- The output must contain an operation count followed by that many pairs `x y`. The count may not exceed `4n`; every operation must have positive `x`, positive `y`, and `x+y<n`.
- Operations are simulated from the input permutation. For `n=3`, the target is the lexicographically smaller of the original permutation and its reverse.
- For larger cases, `ref/<case>.ref` stores the final target permutation from the supplied reference solver. Since the sorted permutation is the lexicographic minimum when the full operation group is reachable, the checker also accepts the sorted permutation for `n>3`.
- The score is based on the number of simulated operations using the statement's zero/lower/logarithmic branches.

## 145 — Number Loop Construction

- Output is line-oriented: exactly 12 rows of 12 characters, preserving spaces and using allowed digits for the mode.
- A dynamic program over row masks tracks partial components, closed interior components, and enclosed outside holes. A final state counts as a solution iff it has exactly one interior loop and no enclosed holes.
- Solution counts are accumulated exactly, but only classification up to 6 is needed for scoring. Zero solutions score 0. The supplied reference outputs for these two cases have zero solutions.

## 210 — Military Exercise

- Commands are processed line by line with `OK` advancing a frame. Empty lines are ignored. Malformed, unknown, or infeasible commands are ignored, as allowed by the statement.
- More than 15000 `OK` frames is invalid; output may end early.
- Movement blocks on an intact red base and consumes fuel only on a successful move. Refueling/reloading occurs only on a blue-base cell and only when the requested amount is available. Attacks consume missiles exactly and are applied to the adjacent cell.
- A red base with defense `0` is treated as already destroyed. The score uses the total value of destroyed red bases and the statement's `0.6 * best_possible` reference.

## 213 — Sequence Shift

- The first output value is a single segment length used for every operation. The operation count may not exceed `230n`.
- Left and right cyclic shifts are simulated exactly, requiring the correct length, bounds, and direction.
- The final permutation must be `1,2,...,n`. The score uses the statement's zero/lower/logarithmic branches.

## 22 — Tree decomposition

- The input tree is augmented with ring edges between its leaves in increasing leaf order.
- The output must be a connected tree with exactly `K-1` edges, `1 <= K <= 4n`, and every bag size at most 4.
- Every original tree/ring edge must occur in some bag. For every original vertex, its bags must form one connected component in the subgraph induced by shared vertices.
- The score uses `K` with the statement's lower/logarithmic formula.

## 225 — Range-set construction

- Output is token-parsed: final count, merge operations, then one requirement ID per query. Extra output is invalid.
- The final count must be between `n` and `2.2e6`. Each merge ID must precede the current count. A merge is valid only when the maximum value in the first set is less than the minimum value in the second, ensuring disjoint ranges.
- Each selected set is checked against the required permutation interval by its minimum/maximum and two independent 64-bit additive fingerprints. This is practical in the checker and avoids retaining every set.
- The score uses the final constructed count and the statement's lower/logarithmic formula. The supplied solver outputs have counts above the 60-point threshold, so their scores are 0.

## 23 — A=B

- Program lines are parsed strictly according to the restricted character set. Empty lines are ignored; the instruction limit is 1000.
- Each ordinary line has one `=`; return lines use `=(return)`. Both pattern and replacement have maximum length 3 and cannot contain reserved characters.
- The first executable instruction is found with an Aho-Corasick automaton. The deterministic test set is generated from `Tid` as specified.
- Each generated case is simulated under the execution and string-length limits and must return the correct substring answer. Per-case scores are averaged.

## 6 — World Map

- The sample-grader input must contain exactly one scenario.
- The output must have `p` row-length declarations, each equal to `p`, followed by a `p x p` integer grid, with `p <= 240`.
- Every country must appear. Adjacent differing cells must correspond to input adjacency pairs, and every input adjacency pair must appear somewhere.
- The score uses the constructed `K=p` with the statement's lower/logarithmic formula.
