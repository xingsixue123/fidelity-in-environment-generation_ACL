# Checker decisions

All checkers print points on the 0–100 scale. For token-based problems 6, 15, 22, 112, 213, and 225, any whitespace separates tokens and any extra non-whitespace token invalidates the answer. Invalid constructions score zero before the stated scoring formula is applied. Output size guards reject files that cannot be processed reliably within the checker limits.

The output byte caps are: 6: 1 MB; 11: 2 MB; 15: 100 KB; 22: 50 MB; 23: 200 KB; 112: 100 KB; 145: 1 MB; 210: 50 MB; 213: 15 MB; 225: 80 MB.

## 6 — World Map

The input has one scenario per file. The output must contain `K`, exactly `K` row lengths equal to `K`, and then `K*K` colors; the blank sample-format line is optional. Every country must appear. The set of differently colored side adjacencies must equal the input edge set. `K` is between 1 and 240. The score uses the stated `1.5*N` reference and logarithmic upper branch.

## 11 — Palindrome Path

The first output line is the move string, kept byte-for-byte apart from CRLF line endings; later blank lines are accepted. Characters outside `LRUD` count as no-op steps. The start is visited before the first step, and blocked moves consume one step. `-1` receives 100 only when some blank cell is unreachable from the start (including an unreachable exit). For a connected blank region, the checker requires a walk. The length limit is one million. An empty first line is valid when it visits everything and ends at the exit.

## 15 — Three-part swap

The checker performs every stated cut and swap. For `n>=4`, the required final permutation is sorted; the operations generate all permutations in this range. At `n=3`, only the first and last entries can be swapped, so the target is the lexicographically smaller of those two reachable states. The operation count must be at most `4*n`.

## 22 — New tree and bags

Empty bags are allowed. Duplicate members are removed before applying the four-distinct-member limit. Original roads and consecutive leaf-ring roads (including the final-to-first road) must each occur together in some bag. The new edges must form a tree. For each original vertex, the bags containing it form a connected subtree exactly when the number of induced new-tree edges equals the number of containing bags minus one; the checker uses this test. The score uses `3*N`.

## 23 — A=B

Every line must be a valid instruction. Spaces and blank lines invalidate the program; one final newline and CRLF are accepted. Empty left or right strings are accepted, as illustrated in the statement. Execution restarts at the first instruction after each replacement. The first matching instruction wins, and it replaces the leftmost occurrence of its left string. A failed string, excessive execution count, or excessive intermediate length makes the whole file worth zero. Successful string scores are averaged.

**Imperfect test generation:** The input provides only `Tid`, while the deterministic random generator, the four hand-picked pairs, and the ordering of the exhaustive blocks are absent from the supplied files. The checker reproduces the owner's described families with a documented approximation: four representative hand-picked pairs for families 1–4; `mt19937` seeded by `Tid/100` for the 100-pair and long random families; and lexicographically ordered `a/b/c` strings of lengths 1–6, divided into ten contiguous blocks for families 10–19. This can differ from the owner's unreleased corpus and can change both validity and score. A wall-clock guard awards zero if simulation cannot finish in 8.5 seconds.

## 112 — SphereSpread

The first token of each `ref/<case>.ref` is the required positive reference distance; a missing or non-positive value is a grader error. The 20 reference files were generated from Fibonacci-sphere points by repelling close pairs and normalizing back to the unit sphere. Iterations vary from 6 at `n=1000` to 46 at `n=123`; the endpoints are 0.105228521835 and 0.310860250136. The checker recomputes all pairwise distances. A point may exceed radius 1 by at most `1e-9`; the claimed minimum must match the actual minimum within `1e-6 * max(1, |claimed|, |actual|)`. The claimed value is scored once validated.

## 145 — Number Loop

Rows must contain exactly 12 significant characters, preserving spaces; CRLF and empty lines after the twelfth row are accepted. Other characters at the ends of a row are stripped, following the owner's parsing rule. The checker enumerates edge assignments under clue and vertex-degree constraints, counts single nonempty loops up to six, and applies the stated buckets and uniqueness formula. A closed loop immediately fixes all other edges to off. **Imperfect resource fallback:** If counting exceeds 8.5 seconds, the checker returns zero; unusually difficult valid grids may therefore be underscored.

## 210 — Fighter simulation

Commands act immediately in output order. A fighter may make at most one successful move per frame; a failed move does not consume that allowance. Refueling and reloading require only current presence on a blue base. Requests beyond remaining supply or free capacity, and attacks beyond carried missiles, are ignored in full. Red bases with defense zero are destroyed from the start and traversable; their value remains in `W` but never enters `V`. Malformed and infeasible action lines are ignored. An unclosed final frame is executed. After the 15,000th `OK`, any non-whitespace content invalidates the file. Output above 50 MB scores zero.

## 213 — Sequence Shift

The chosen segment length is fixed for all operations, and every interval, direction, and step is simulated. Zero operations receive 100 only after checking that the input is already sorted. The limit is `230*n`; the physical reference is `23*n`.

## 225 — Required sets

Each merge must reference earlier sets and satisfy `max(left)<min(right)`. The checker tracks cardinality, endpoints, and two independent 64-bit additive fingerprints of each set. A requirement is checked against the fingerprints of the permutation interval and its length. This is probabilistic equality verification with negligible accidental collision probability, rather than a full materialization of up to 2.2 million sets. The reference is 880000, and the count includes the `n` initial singletons.
