# Checker decisions

All scores printed as `POINTS` are on the 0–100 scale. Invalid constructions receive 0. For token formats, any whitespace separates tokens and extra non-whitespace tokens invalidate the answer. Except where a format is line based, integer tokens are parsed as signed decimal numbers. Output size caps reject oversized files instead of scoring a prefix.

## 6 — World Map

The input has one scenario. Require `K`, then exactly `K` row-length tokens equal to `K`, then exactly `K²` colors. Check every country appears and that the set of color adjacencies equals the input edge set. The reference is `1.5N`; no reference file is used.

## 11 — Palindrome Path

Use the first output line verbatim, permitting CRLF and later blank lines. Other bytes on the first line, including lowercase and spaces, are no-op steps; they still count and must satisfy the palindrome condition. An empty line is a zero-move walk. Accept `-1` only when some blank cell or the exit is unreachable from the start in the ordinary grid graph. This uses the assumption that every connected instance has some palindrome walk satisfying the task. The reference is `12*b*max(n,m)`.

## 15 — Three-part swap

Simulate each operation and require the final permutation to be `1..n`; this is the lexicographic optimum for the supplied `n=1000` files. Require at most `4n` operations. The reference is `2n+1`.

## 22 — Tree decomposition

Allow empty bags and deduplicate repeated members before applying the size-four limit. Check all original tree and leaf-cycle edges occur together in some bag. Check the new graph is a tree and, for each original vertex, its bags induce a connected subtree by counting shared tree edges. Require `K≤4N`. The reference is `3N`.

## 23 — A=B

Require 1–1000 nonempty instruction lines with no spaces and only the specified characters. A single final newline and CRLF are allowed; another blank line is invalid. Empty left or right strings are allowed. Simulate first applicable instruction, leftmost replacement, return, execution count, and intermediate length. One failed generated string zeros the file; otherwise average its per-string score. The reference is `max(2L²,50)`.

**Imperfect:** The input files contain only `Tid`; the exact string generator and its random number calls were not supplied. The checker implements the owner’s described families: four representative hand-picked pairs, 100 random/mutated pairs, 100 prefix or suffix pairs, the specified long pairs, and ten consecutive blocks of all length-1-to-6 `abc` pairs. It seeds `mt19937` with `Tid/100`. Exact random families, the four hand-picked strings, and the exhaustive ordering could differ from the owner's hidden generator. Runs exceeding 8 seconds are rejected to preserve the checker limit.

## 112 — SphereSpread

Require exactly one finite claimed distance and `n` finite triples. Permit a radius up to `1+1e-9`; require the claim and computed minimum to differ by at most `1e-6*max(1,|claim|,|actual|)`. Score the **claimed** positive distance. Read the first positive number from the passed reference file; missing or invalid references exit as grader failures.

**Imperfect reference:** The supplied input directory contains no stored reference outputs or exact reference numbers. I supplied per-case `.ref` files by interpolating between the owner’s approximate endpoints `R(1000)=0.1052` and `R(123)=0.3109` with a power law. The checker uses those stored values exactly, but they may differ from the intended exact references.

## 145 — Number Loop

Read exactly 12 rows of 12 significant characters. Strip non-space, non-digit characters only from row ends, so CRLF works but missing trailing spaces are invalid. Permit empty lines after row 12. Enforce the fixed clue template and allowed digits for the input mode. Backtrack over grid edges with vertex degree and clue propagation, count single nonempty loops up to six, then apply the stated bucket and unique-solution formulas. The reference `44.8` is computed in code.

**Imperfect:** Search is stopped after 8 seconds and an unresolved puzzle gets 0. Easy and strongly constrained puzzles are classified, but a difficult valid puzzle could be under-scored. For example, an all-2 grid reaches the search limit.

## 210 — Fighter scheduling

Execute commands immediately in output order. A fighter can make one successful move per frame; failed moves leave its move available. Refuel and reload whenever on a blue base, including after a move. Over-capacity, over-supply, nonpositive, or over-carried requests are ignored rather than clamped. Defense-zero red bases start destroyed, remain traversable, and their attacks are ignored. Malformed and infeasible commands are ignored. An unclosed final frame executes; any non-whitespace content after the 15000th `OK` invalidates the output. Outputs over 80 MB get 0. Compute `W` from input red values and use `0.6W` as reference. If `W=0`, score 0 as specified by the low-score expression.

## 213 — Sequence Shift

Require a single chosen width and simulate each left or right rotation, checking bounds, `m≤230n`, and the final identity permutation. The reference is `23n`.

## 225 — Persistent set merges

Validate each merge in order using the minimum, maximum, and size of each set. Since `max(A)<min(B)`, the sets are disjoint. Compare requested sets using two independent 64-bit XOR fingerprints of their values and the exact set size; the collision risk is negligible but nonzero. This avoids storing up to 2.2 million explicit sets. Require exactly `q` result IDs and no extra tokens. The reference is 880000 and `cnt_E` includes the initial `n` singletons.

## Verification

Compiled all six C++ checkers with the requested C++17 command. Exercised valid and invalid small outputs for every problem, including format rejection, score branches, zero-cost cases, 15000-frame handling, defense-zero scoring, a 100000-vertex tree construction, and a 2.2-million-node set construction. The three limitations above are the remaining known gaps.
