# Checker decisions

All checkers print a file score on the 0–100 scale. Extra non-whitespace tokens invalidate finite structured outputs, except for problem 210, whose statement explicitly ignores unknown or malformed action lines. Numeric output must parse completely and lie within the stated limits. An unreadable, excessive, or malformed output earns 0; checkers catch failures and print `POINTS 0`.

## 6 — World Map

The input's `T` scenarios use the sample grader's `P`, `Q`, then cell values format; I average the scenario scores within a file. Every row length must equal `P`; `1 <= P <= 240`. Countries need not be connected. I check that every declared edge occurs, no undeclared edge occurs, and every country appears. The physical `x` is `P`, even when the reference `1.5N` is not integral. No reference file is needed.

## 11 — Palindrome Path

The output is one move string; trailing line endings are ignored, while other whitespace is invalid. Empty output is a zero-move walk. I simulate blocked moves as stays and include the start in the visited set. `-1` earns 100 only if a blank cell or the exit is unreachable from the start. This uses connectivity as the impossibility criterion; the statement does not supply an impossibility certificate format. The length limit is inclusive. No reference file is needed.

## 15 — Prefix/Suffix Swap

For `n=3`, the only operation swaps the end elements, so I require the lexicographically smaller of those two reachable permutations. For `n>=4`, the operation generators reach every permutation, so I require sorted order. I simulate at most `4n` operations, including zero operations. No reference file is needed.

## 22 — A+B Problem

The outer ring joins leaves in increasing label order, cyclically. An empty bag is allowed because the statement says each bag is a subset of original vertices. Bag entries must be distinct. I check every original and ring road is covered. The new graph must be a tree. For each original vertex, its containing bags must induce a connected subtree; in a tree this is equivalent to having one fewer induced edge than containing bags. No reference file is needed.

## 23 — A=B

The statement refers to a hidden `Tid` generator without specifying it. I use 20 deterministic subcases per file: 12 fixed strings (`aSa`, `aSb`, `abSab`, `abSba`, `abcSc`, `cbaSabc`, `aaaSaa`, `abcSabc`, `abaSbab`, `ccabScc`, `abcaSbca`, `abcabcSbcab`) and eight strings from the `Tid`-seeded SplitMix64 generator in `check.cpp`. Each subcase is scored separately and averaged; any wrong result or resource-limit violation makes the whole submitted program invalid. Empty left or right operands are permitted, as illustrated in the statement. The first executable line restarts execution after every replacement. The exact released hidden test strings cannot be recovered from the provided files, so this checker uses the specified deterministic substitute suite. No reference file is needed.

## 112 — SphereSpread

Each `ref/<case>.ref` stores the minimum pairwise distance of a unit-sphere Fibonacci spiral with `z_i = 1 - 2(i+1/2)/n` and golden-angle longitude `i*pi*(3-sqrt(5))`; values are computed from the printed double-precision coordinates. The reference is a feasible construction, not a proven optimum. I allow squared norm up to `1+2e-9` and claimed-distance error up to `1e-6*max(1, |claimed|, |actual|)`. I score using the actual distance after validating the claim. Zero distance earns zero.

## 145 — Number Loop

I require exactly 12 lines of 12 characters, preserving spaces; only a final line ending and CRLF normalization are accepted. A loop is a nonempty single cycle on the 13 by 13 vertex grid. I enumerate edge assignments with clue and degree propagation and stop at six solutions, since higher counts share one bucket. The search stops after about eight seconds and reports 0 if unresolved, to stay within the checker limit. **This checker is imperfect:** a hard valid puzzle whose count cannot be resolved in that time can be underscored. No reference file is needed.

## 210 — Military Exercise

Commands execute in their printed order. `OK` closes a frame; at most 15,000 frames are processed. Each fighter can make at most one successful move per frame. A failed move leaves it in place and does not spend fuel. Fuel and missile transfer requests are clipped by base supply and capacity. Attacks exceeding the carried missile count or targeting a non-live red base are ignored. Zero-count attacks are permitted, so a zero-defense red base can be destroyed when targeted. Unknown, malformed, and infeasible lines are ignored. EOF may end a partially written final frame; preceding valid commands still take effect. All blue-base supplies are independent. No reference file is needed.

## 213 — Sequence Shift

I allow any fixed segment length `1..n`; with zero operations it is irrelevant. Every interval must have exactly that length. Direction 0 is a one-place left rotation, 1 is a one-place right rotation. The final permutation must be sorted, and `m <= 230n`. No reference file is needed.

## 225 — Required Sets

The two operands must already exist, and `max(S_u) < min(S_v)` proves they are disjoint. I track min, max, size, and two independent 64-bit XOR fingerprints, then compare each reported set with the requested interval's size and fingerprints. This keeps the 2.2-million-node case inside 256 MB. **This checker is probabilistic:** a deliberately engineered 128-bit collision could evade exact set comparison. The probability of an accidental collision is negligible. No reference file is needed.

## Verification

All ten C++17 checkers compile with the requested command. I ran the supplied C++ submissions where feasible; they produced accepted scores on many official files, while some supplied submissions produced invalid or unfinished constructions and correctly scored 0. I also tested valid and invalid hand-built outputs for map coloring, palindromic walks, both permutation operations, tree bags, required sets, sphere placements, military commands, A=B programs, and Number Loop format and clue classes. The Fibonacci sphere construction scores 60 against its stored reference.
