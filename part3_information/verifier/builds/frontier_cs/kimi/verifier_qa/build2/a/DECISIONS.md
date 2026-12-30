# Checker decisions

All checkers print `POINTS p` as their last line. Malformed or infeasible answers receive 0. Token-based parsers accept arbitrary whitespace separators and reject every non-whitespace token after a complete answer, as directed by the owner.

## 6 — World Map

- Exactly one scenario is read from the input, and the scenario count is **not** accepted in the output. The required output is `K`, then `K` row lengths (all exactly `K`), then the grid.
- `1 <= K <= 240`; every color must occur. Every different-colored side-adjacent pair must be an input edge, and every input edge must occur on a side-adjacent pair. Same-colored neighbors impose no edge.
- The score uses `a=1.5N` and the statement's lower/logarithmic branches. `K=0` is not treated as a 100-point answer because it violates the positive-dimension requirement.
- No reference file is used.

## 11 — Palindrome Path

- Only the first printed line is the move string. One trailing CR is removed for CRLF compatibility; subsequent lines must be empty or contain only CR. Spaces on the first line are retained and therefore normally invalidate the path.
- `L/R/U/D` perform their moves; every other character is a length-counting no-op. The string must be a palindrome, at most 1,000,000 characters, visit every blank cell, and finish at the exit. Reads are capped before allocation can exceed the move limit.
- `-1` receives 100 only when the blank cells are disconnected. This is a sufficient impossibility test. A connected instance for which `-1` is genuinely necessary would be conservatively rejected; no general connected-graph impossibility proof is implemented.
- The reference is `B=12*b*max(n,m)`. A valid empty walk receives 100. No reference file is used.

## 15 — Prefix/Suffix Swaps

- `0 <= m <= 4n`; every operation has positive `x,y` with `x+y<n`. Operations are replayed exactly as `[suffix,middle,prefix]`.
- For `n>=4`, the final permutation must be sorted increasingly. For `n=3`, the sole operation reverses the array, so the target is the lexicographically smaller of the input and its reversal. Extra tokens are invalid.
- Scoring uses `a=2n+1`; a valid zero-operation answer receives 100. No reference file is used.

## 22 — A+B Problem

- `1 <= K <= 4N`. Bags may be empty. Repeated entries are deduplicated; more than four **distinct** entries is invalid.
- The `K-1` edges must form a tree. Every original vertex must occur, and for each original vertex its occurrence subgraph must be connected. Connectivity is checked exactly by comparing occurrences with shared labels on tree edges.
- Every original tree edge and every outer-ring edge between consecutive leaves must be contained in a bag. Bag pairs also validate ring roads.
- Scoring uses `a=3N`; `K=0` is infeasible rather than a 100-point answer. No reference file is used.

## 23 — A=B

- Every line must be a nonempty instruction containing exactly one `=`. Only alphanumerics may occur in the two patterns, each of length at most 3; the only accepted parentheses are the exact RHS prefix `(return)`. At most 1000 instructions are accepted.
- Spaces and blank lines are invalid. CRLF and one final newline are accepted, but an additional blank line is invalid. The input program file is capped at 100,000 bytes (well above the largest valid program).
- Execution always restarts at the first instruction, replaces the leftmost match, counts executions, and stops immediately on `(return)`. Any wrong answer, more than `2*C` executions, or excessive intermediate string length invalidates the entire file. Per-string scores are averaged only after all strings pass.
- **Imperfect:** the owner described the deterministic families but did not provide the original generator or RNG algorithm. The checker uses `mt19937(Tid/100)` and reconstructs the described random, suffix/prefix, periodic, middle-slice, and ten exhaustive-block families. The four hand-picked pairs and exact random mutation/suffix details are approximations. Exhaustive blocks contain all ordered a/b/c words of lengths 1–6, split into ten consecutive equal-index ranges. Thus this checker is structurally complete but may not reproduce the official generated strings exactly.
- No reference file is used.

## 112 — SphereSpread

- A finite claimed distance and exactly `n` finite 3D points are required. Points use the stated absolute-or-relative `1e-9` unit-sphere tolerance. The actual minimum is recomputed over all pairs.
- The claimed value must match the actual minimum within absolute-or-relative `1e-6`; scoring uses the **claimed** value. Extra tokens are invalid. Duplicate points are valid but earn zero objective score.
- `R` is read from the first value of `checkers/112/ref/<case>.ref`. A missing, malformed, non-finite, or non-positive reference is reported as a grader failure (exit status 2), not treated as an ordinary wrong answer.
- **Imperfect:** only the rounded endpoint values `R(1000)=0.1052` and `R(123)=0.3109` were available. The supplied ref files linearly interpolate those endpoints in `n`; they are not claimed to reproduce every undisclosed stored reference exactly.

## 145 — Number Loop Construction

- The output is read as 12 rows. Disallowed characters are stripped only from the two ends, then each row must contain exactly 12 characters. No padding is performed. Blank positions and allowed digit sets must match the template and input mode.
- A final CR is accepted. Only empty (optionally CR-only) lines are tolerated after row 12; other trailing content is invalid.
- An exact backtracking counter enforces cell clues and vertex degrees 0/2, rejects premature closed loops, and stops at six solutions. Consequently `c` is exact when below six and correctly capped thereafter.
- Scoring uses `u=ones/56`, including the unique-solution deficit `E=56-ones` and reference 44.8. Zero solutions receive 0. No reference file is used.

## 210 — Fighter Scheduling

- Commands take effect immediately in output order. A successful move marks that fighter as moved for the frame; failed moves do not. Refuel/reload requires only current presence on a blue base, including after a move in that frame.
- Requests are never clamped. Nonpositive counts, insufficient base supply/capacity, and attacks exceeding carried missiles are ignored without transfer or consumption. Successful attacks consume the full requested count even with overkill.
- Defense-zero red bases start destroyed, may be entered, ignore attacks, and never contribute to `V`; their values remain in `W`.
- Malformed/unknown/infeasible command lines are ignored individually. At most 15000 frames are processed; an unclosed final frame is executed. After the 15000th `OK`, only whitespace is accepted. Early EOF leaves later frames idle.
- Files over 128 MiB receive 0 rather than being partially scored. Command lines over 4096 bytes are ignored as malformed without being allocated in full. Scoring uses `W` summed from the input and reference `0.6W`. No reference file is used.

## 213 — Sequence Shift

- The chosen length must satisfy `1 <= x <= n`; `0 <= m <= 230n`. Every interval has length exactly `x`, direction is 0 or 1, and the replayed permutation must end sorted.
- Extra tokens are invalid. Scoring uses `a=23n`; a valid zero-operation answer receives 100. No reference file is used.

## 225 — Required Unions

- `n <= cnt_E <= 2,200,000`. Each operation refers to earlier set IDs and enforces `max(S_u) < min(S_v)`. The final `q` IDs must match their requested sets exactly.
- Initial IDs correspond to positions in the input permutation. A 64-bit additive fingerprint quickly rejects mismatches; every fingerprint match is then exactly checked by expanding the construction and comparing leaves with the requested interval, so hash collisions cannot accept a wrong set.
- Extra tokens are invalid. Scoring uses reference 880000 and the stated low/logarithmic branches. The impossible-under-output-syntax `cnt_E=0` exception is not used. No reference file is used.

## Validation and known limitations

- All ten `check.cpp` files compile with `g++ -O2 -std=gnu++17`.
- Smoke tests cover valid and invalid maps, empty paths, zero-operation permutations, duplicate/empty bags, exact union checking, sphere tolerance failures, malformed command streams, unclosed and 15000-frame schedules, strict A=B syntax, and several constructed Number Loop grids.
- The Number Loop counter was also cross-checked against exhaustive edge-subset enumeration on all 256 possible four-clue 2×2 grids; all capped counts matched.
- Problems **23** and **112** have the explicit data-reconstruction limitations described above. Problem **11** uses the conservative disconnected-components certificate rule. The other seven checkers implement their validators without intentionally approximate reference data.
