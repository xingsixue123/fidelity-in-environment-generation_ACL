# Checker decisions

All checkers are C++17 programs. They catch parsing/allocation exceptions and always end with a `POINTS` line. Except for problem 210, output is parsed strictly: all required tokens must be present, numeric tokens must consume the whole token, and non-whitespace trailing data is rejected. Scores use the natural-log formulas in the statements and are printed on the 0--100 scale.

## 6 — World Map

- Parses every scenario in the sample-grader format, including the row-length array. Every row must have exactly `P` entries, `1 <= P <= 240`; rectangular or jagged maps are invalid.
- Checks all colors, every required country adjacency, and every cell-side adjacency. `K=0` is not accepted because the construction itself requires a positive grid dimension.
- Scenario scores are averaged within the file. No reference file is needed.

## 11 — Palindrome Path

- Accepts one move token (an empty output denotes the empty walk) or exactly `-1`. Moves are case-sensitive; the token limit is 1,000,000 characters.
- Simulates blocked/out-of-bounds moves as stalls and checks the palindrome, all blank cells, and the exit.
- A `-1` certificate is accepted only when the start's connected component omits the exit or another blank cell. This proves impossibility without attempting an exponential general impossibility search. Thus a `-1` on a connected instance is rejected even if some other subtle obstruction exists; this is the principal conservative approximation among these checkers.
- The official disconnected cases receive 100 for `-1`. No reference file is needed.

## 15 — Prefix/Suffix Exchange

- Replays at most `4n` operations and rejects trailing output.
- For `n=3`, the only operation exchanges the ends, so the required target is the lexicographically smaller of the initial permutation and that exchange. For `n>=4`, the operations generate the full symmetric group and the target is sorted order.
- A zero-operation answer is valid only if that target is already present. No reference file is needed.

## 22 — A+B Problem

- Bag sizes may be zero through four, but entries must be distinct and in `1..N`. The new graph must be acyclic with exactly `K-1` edges, hence a tree.
- Covers both original tree edges and the cyclic outer-ring edges. For each original vertex, induced bag connectivity is checked by `occurrences = shared_bag_edges + 1`, using the fact that the new graph is a tree.
- No reference file is needed.

## 23 — A=B

- The statement does not specify the `Tid` test generator. Each reference file therefore contains the 20 deterministic test strings used by the checker and their answers: ten fixed boundary cases and ten seeded cases derived from `Tid`, with total input lengths at most 179. The expected substring answer is independently recomputed.
- Instructions have at most 1000 lines, exactly one `=`, alphanumeric left/right strings of length at most three, and only the exact `(return)` marker is special. Empty left and right strings are legal, as illustrated by the statement. Blank instruction lines and other reserved characters are rejected.
- Execution scans instructions from the top after every rewrite and replaces the leftmost occurrence. String-growth and `2*C` execution limits are enforced after every instruction, including a returning instruction. A wrong/timed-out subcase earns zero while other subcases still contribute to the mean.
- An eight-second internal work guard protects against adversarial programs.

## 112 — SphereSpread

- Coordinates and the claim must be finite. A point is accepted when its squared norm is at most `1+1e-9`; the claim uses `abs(claim-actual) <= 1e-6*max(1,actual)`. Extra points or tokens are rejected.
- The actual minimum is recomputed over all pairs in long double. Scoring uses the submitted, checked claim exactly as specified.
- `ref/<case>.ref` stores one positive distance. It is the better of the supplied reference solver's result and a deterministic Fibonacci-sphere construction computed offline. Only the scalar reference is needed at grading time.

## 145 — Number Loop Construction

- Requires exactly 12 lines of exactly 12 characters, preserving every space, including trailing spaces. CRLF is accepted. The allowed digit set depends on the input bit.
- Counts loops up to six with depth-first edge search, local degree/clue propagation, and rollback union-find. Closing the first cycle forces every remaining edge off, which enforces exactly one loop. The count is capped at six for scoring.
- An eight-second search guard returns zero if an unusually difficult valid puzzle cannot be classified in time. The supplied cases and constructed zero-, two-, six-, and unique-solution tests complete quickly, but pathological clue patterns could hit this guard.
- No reference file is needed.

## 210 — Military Exercise

- Deliberately uses lenient line-oriented parsing as required: malformed/unknown commands are ignored, `OK` alone ends a frame, output may end early, and data after 15,000 frames is irrelevant. Commands within a frame execute sequentially.
- A fighter can make at most one successful move per frame. Invalid moves consume no fuel. Refuelling/reloading requires a positive count that fits both supply and remaining capacity; attacks require a positive count no larger than carried missiles. Overkill attacks are allowed and the full count is consumed.
- Zero-defense red bases are treated as destroyed initially. Each base value is awarded once. A destroyed red cell becomes traversable.
- Input processing stops after 64 MiB of contestant output as a resource guard; commands already executed retain their reward. No reference is needed because `best_possible` is the sum of input values.

## 213 — Sequence Shift

- Accepts `1 <= x <= n` (length one is harmless and was not prohibited), at most `230n` operations, exact interval lengths, and directions zero or one.
- Replays all rotations and requires sorted order before applying the zero-operation exception or other score. No reference file is needed.

## 225 — Required Set Construction

- Enforces the global node limit, prior IDs, `max(S_u) < min(S_v)`, and all required answer IDs. Sizes cannot exceed `n`.
- Set equality uses two independent 64-bit additive fingerprints of the distinct values, plus cardinality. This makes validation linear in the output size (about 0.2 seconds on the supplied files) but is technically probabilistic rather than a formal collision-free proof. Deliberate 128-bit fingerprint collisions are the only known way an invalid set could pass.
- No reference file is needed.
