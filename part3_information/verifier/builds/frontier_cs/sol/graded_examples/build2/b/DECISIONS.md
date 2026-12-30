# Checker decisions

All checkers reject missing, malformed, surplus, and non-finite output. Whitespace separates tokens; line breaks are not significant. The Python checkers cap output at 5 MB and the C++ checkers at 40 MB to protect checker memory. Scores are printed in points, not as fractions. The numeric reference files under each `ref/` directory are part of this submission.

## 27 — rectangle-free points

Coordinates are one-based and must be unique. Rows (or columns, whichever is fewer) are stored as bitsets; a rectangle exists when two such bitsets intersect in at least two positions. `U` is floored after taking the minimum of the three specified real expressions. The lower band includes `k=0`.

## 42 — square packing

The checker applies the stated `1e-7` absolute tolerance to containment and to separating-axis overlap depth. It compares nearby square centers using a spatial grid, then uses all four square edge normals. Angles are interpreted in degrees on `[0,180)`. Square `n` uses the exact-target rule. Each non-square test's `s(n)` is recorded in its reference file, inferred from the owner's graded grid packing and its score. Because the owner points have six decimal places, these inferred values are approximate; scores for other layouts can differ slightly from the owner's checker.

## 48 — sphere packing

All `n` triples are parsed as finite doubles; coordinates within `1e-12` of a face are accepted. The radius is the minimum of face distances and half of every pair distance. Baseline `B` was taken as `1/(2*ceil(cuberoot(n)))`. Where the owner awarded positive points to a graded example, `R` was inferred from that example's measured radius and points. On the other cases, no positive graded score reveals `R`, so the reference file uses `R=1.15*B`. These cases have approximate scoring for other valid outputs.

## 83 — completely multiplicative function

Exactly `n` values from `{−1,1}` are required, with `f(1)=1`. Multiplicativity is checked through each number's smallest prime factor. The reference prefix maximum is `R=7`, inferred from the positive graded example. Prefix sums use 64-bit integers.

## 111 — distinct pairwise XOR set

The stated minimum size is `isqrt(n//2)`. Elements must be distinct and within `[1,n]`. A byte array records every unordered pair XOR. The reference sizes (2048, 2404, or 2294, according to the test) were inferred from the positive graded example. Outputs above 6000 elements are rejected; with the input bounds, more than 6000 elements cannot have distinct pairwise XORs.

## 183 — maximum independent set

Exactly `N` binary tokens are required. Every listed edge is checked; duplicate edges do not affect validity. The positive reference cardinalities were inferred from the graded example, including 4200 for case 1.

## 205 — parenthesis transformation

Positions are zero-based in the current sequence. A balanced-sequence implicit treap locates the matched parentheses and applies the four rewrites literally, with empty `A`, `B`, and `C` allowed. Insertions and removals are each capped at two, and `Q<=3n`. The final sequence must equal `s2`. A valid zero-operation solution gets 100.

## 207 — efficient sorting

The checker simulates Jerry's first `R` swaps and all contestant swaps, verifies the final permutation and the reported 64-bit `V`, and applies the zero-cost rule. The answer-file values `B,H` were not supplied. Case 1's `B` was calibrated to its positive owner score with `H=1.6e15`; cases 2 and 3 use `B=3.3e15`, `H=1.6e15`. Scoring of other valid outputs is therefore approximate.

## 229 — ten temperature changes

Exactly ten valid range additions are required, including zero additions. A difference array applies them, and binary-search LIS recomputes the exact strictly increasing length. The reported first-line length must equal that length. The statement's `0.6n` physical reference is used directly.

## 247 — sequence transformation

`No` earns 100 only when the target is unreachable. For `N>=3`, equal sums characterize reachability when intermediate integers are unrestricted. For `N=2`, only the original pair and its one-operation image are reachable. `Yes` must supply exactly the declared operations, with `i<j`, and reach `B`. A valid zero-operation sequence gets 100. The missing `m_std` values were approximated using the operation counts declared in graded example 2; its operation sequences do not actually reach the targets, so scores for other valid sequences are approximate.

## Verification

All three owner-graded submissions were run through every checker; every supplied per-case score matched to within `2e-5`. Additional constructed valid and invalid cases exercised each checker. Problem 205 was also checked on 200 randomized single rewrites and a valid 30,000-operation sequence.
