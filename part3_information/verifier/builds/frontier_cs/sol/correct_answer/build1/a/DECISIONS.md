# Checker decisions

All checkers print points on the 0–100 scale. Whitespace separated numeric formats accept ordinary ASCII whitespace and reject extra tokens. Integer fields must be decimal. Malformed output earns zero except in problem 210, whose statement directs the simulator to ignore malformed action lines. Output reads are bounded so a very large file cannot exhaust checker memory. Scores use the stated physical reference and natural logarithm.

## 6 — World Map

The grader format is repeated once per scenario: `P`, then `P` row lengths, then the rows. Each row length must equal `P`. Every country must occur; the set of distinct side adjacencies must equal the input edge set. A file with several scenarios gets their mean score. The supplied reference program produces valid but sometimes zero scoring large maps.

## 11 — Palindrome Path

The optional single trailing newline (CRLF also accepted) is removed; no other trailing whitespace is allowed. Empty output is treated as the empty move string. Blocked moves leave the position unchanged and count as moves. A `-1` claim earns 100 only when some blank cell is unreachable from the start. This uses connectedness as the existence criterion for these mazes; no general palindrome existence proof is embedded, so this is a limitation if a connected maze lacks a feasible palindrome.

## 15 — Permutation operation

For `n>=4`, the lexicographic target is the sorted permutation; for `n=3`, only the original permutation and its first/last swap are reachable. Every operation is applied exactly as stated. The `m=0` full score applies only after validating the target.

## 22 — Tree decomposition

Empty bags are allowed by the subset wording. Bags must have distinct members. The original tree edges and consecutive leaf cycle edges must each occur together in some bag. The output graph must be a tree. For each original vertex, its occurrence bags form a connected induced subtree; this is checked by counting shared output edges, since a subset of a tree induces a forest.

## 23 — A=B

The statement does not disclose the generator for the hidden strings, so its exact official test suite cannot be reconstructed. This checker deterministically generates 30 strings from `Tid`: eight fixed boundary cases, twenty seeded random cases, and two length-100 cases, including both present and absent substrings. It simulates first matching instruction, leftmost replacement, return, execution limits, and intermediate length limits. Empty match and replacement strings are allowed by the examples. The file score is the mean over generated strings, provided all are correct. **Imperfect:** correctness and score can differ from the undisclosed original generator, especially on longer strings.

## 112 — SphereSpread

`ref/<case>.ref` holds the minimum distance of a deterministic Fibonacci sphere placement for that case. The claimed distance is checked against the actual geometric minimum. Coordinates use a radial tolerance equivalent to `1e-9` at the unit sphere; claimed distance uses `1e-6` absolute or relative tolerance. Scoring uses the actual distance, so rounding the claim cannot increase points.

## 145 — Number Loop

The output preserves all 12 spaces per row exactly. The solver assigns grid edges, propagates vertex degree and clue constraints, rejects premature separate cycles, and counts valid single loops up to six. The one-clue count uses denominator 56 as stated. **Imperfect:** search stops after seven wall seconds and awards zero if it cannot finish classification; this can underpay difficult constructions. The all-zero supplied construction is classified within the limit, while the supplied all-one construction reaches this cutoff.

## 210 — Fighter scheduling

Commands take effect in line order. Each fighter may make at most one successful move and one successful attack per frame; fuel and missile transfers may repeat within a frame. A transfer must fit both the remaining base stock and fighter capacity in full. Malformed and infeasible lines are ignored; `OK` ends a frame; EOF ends the current frame and leaves later frames idle. A red base with defense zero is destroyed initially because its cumulative damage already meets its defense. Destroyed red cells may be entered. No map cells other than live red bases block movement, as the movement rule specifies. **Ambiguity:** the statement does not expressly say whether a fighter may both move and attack in one frame; this checker permits it.

## 213 — Sequence Shift

The chosen window length is fixed throughout, including when `m=0`. Shift direction `0` rotates left and `1` rotates right. A zero operation solution earns 100 after sorting is confirmed.

## 225 — Set construction

Each merge must satisfy strict `max(left)<min(right)`. To handle up to 2.2 million sets within 256 MB, each set stores its minimum, maximum, size, and two independent 64-bit element fingerprints. Required intervals are checked against prefix fingerprints and exact sizes. **Imperfect:** the fingerprint comparison has a negligible accidental collision probability; it is not a proof of exact set equality against a deliberately constructed collision.
