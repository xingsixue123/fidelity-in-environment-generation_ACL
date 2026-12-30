# Checker decisions

All ten checkers are C++17 (`checkers/<id>/check.cpp`). Each directory has its own copy of the shared
header `checklib.h`; the master copy is `common/checklib.h`, and `tools/build.sh` copies it into each
directory and compiles. Every checker is complete and has been tested; none is known to be imperfect.
Usage: `check <input> <output> [reference]`. The last stdout line is always `POINTS <x>`.

## Rules shared by all problems

| Topic | Decision |
|---|---|
| Token stream | Output is read as whitespace-separated tokens (space, tab, LF, CR, VT, FF). Line layout is never enforced, so CRLF and extra blank lines are fine (owner Q11). Any other byte (NUL, a BOM, a comma) is part of a token and makes it malformed. |
| Integers | Strictly `-?[0-9]+`. `+`, leading zeros and `-0` are format errors scoring 0 (Q11). Values far outside the allowed range (over 4e18) are rejected. |
| Reals (42, 48) | Optional sign, then digits with at most one decimal point (at least one digit in total), then an optional `e/E[+-]digits` exponent. Hex floats, `inf` and `nan` are rejected, and so is any value that overflows to infinity (Q17). Underflow to 0 is accepted. Tokens are parsed as a stream: the first 800 significant digits are kept, plus a sticky digit that preserves correct rounding. So tokens of any length (for example 100,000 leading zeros) are read correctly without using extra memory. |
| Trailing content | After the last token the answer requires, only whitespace may follow. Anything else scores 0 (Q12). |
| Output size | A contestant output file larger than 1 GiB scores 0 without being read (Q18, my judgment). No correct program writes that much within its 1–10 s limit. Every file up to that size is fully processed: 1 GiB of trailing whitespace takes 0.65 s. |
| Reported score | Diagnostic lines, then `ratio <P/100 to 12 decimals>`, then `POINTS <P to 10 decimals>` (Q16). P is clamped to [0, 100], and NaN becomes 0. |
| Score rule | Every problem uses the same rule: P equals the lower band if that band is at most 60, otherwise P = min(100, 60 + ln r), where r is the improvement factor. If floating-point noise in r would put P just below 60 on the upper branch, P is clamped to 60. |
| Missing output file | Treated as an empty output, so 0 points. |
| Reference files (Q19, my judgment) | `ref/<case>.ref` files contain only the owner's scalar reference values (`R 2048`, `MSTD 649`, `IMPOSSIBLE`, `B … H …`). They never contain a solution, so a contestant who could read them would gain nothing useful. They are written by `tools/gen_refs.py`. |
| Fallback references | If the reference file is empty or missing, each checker uses the same values from a table embedded in its source. 111 looks them up by n, 183 by (N, M), 247 by an FNV-1a hash of the input, and 83/207 use constants. If no value can be found, the checker prints "checker misconfigured" and 0. That cannot happen on the official tests. |
| Score-0 shortcuts | Validation is skipped only where every possible output already scores 0 (exactly 0.0000000000), whether valid or not. This applies to 247 with M ≥ 2·m_std, to 111 when m makes distinct XORs impossible by pigeonhole, and to 42 with L > 1e15. |

## 27: rectangle-free set
- Expected output: k in [0, n·m], then exactly k pairs (r, c) within the grid. Duplicate points are invalid.
- Rectangle test: points are grouped by their coordinate in the larger dimension. Within each group, every pair of coordinates in the smaller dimension (min(n, m) ≤ 316) is enumerated, and a pair appearing twice is a rectangle. At most C(316, 2) + 1 pairs are ever enumerated.
- U = floor(min(n√m + m, m√n + n, nm)) is computed exactly with integer square roots: m + isqrt(n²m), and so on.
- A valid k = 0 scores 0. No reference file is used.

## 42: squares in a square
- Expected output: exactly 1 + 3n reals. Each angle must satisfy 0 ≤ a < 180, checked exactly on the parsed double with no tolerance. So `180` and `-1e-9` are invalid, while `-0.0` is valid.
- Containment (Q13): each square's axis-aligned bounding box, with half-extent (|cos a| + |sin a|)/2, may extend beyond [0, L]² by at most 1e-7. This uses the claimed L, and the claimed L is also the scored quantity.
- Overlap (Q13): separating-axis test on the 4 edge normals. A pair passes if on some axis the projections overlap by at most 1e-7. Candidate pairs come from a hash grid of 1.5-wide cells (squares whose centres are more than √2 apart cannot overlap), and each square is checked against its 3×3 neighbourhood. In a valid packing each cell holds only a few squares, so n = 75,592 takes about 0.03 s.
- s(n) (Q1): the 15 recorded values, with s(n) = 2·s(⌈n/4⌉) applied until n ≤ 100. I checked that all 20 official n land on recorded values, and none of them is a perfect square.
- For a perfect-square n, the score is 100 if L ≤ √n + 1e-12, otherwise 0. If a non-square n lands on an unrecorded value, the checker reports misconfiguration and gives 0; this never happens on the official tests.
- If L > 1e15, the checker prints 0 without checking the geometry. A valid packing would score below 1e-10 anyway, and this avoids cell-index overflow.
- Side effect of the owner's rule: for most n > 100 the recorded s(n) exceeds ⌈√n⌉. The plain grid baseline therefore scores slightly above 60 (for example 60.046 for n = 75,592). That is intended by the rule as given, so I did not change it.

## 48: spheres in a cube
- Expected output: exactly 3n reals, each in [−1e-12, 1 + 1e-12].
- ρ = min(½·min‖ci − cj‖, min distance to a face), computed in plain double precision with an O(n²) loop: 4,096 points take 0.01 s.
- A coordinate within the tolerance but slightly outside the cube gives a negative face distance, hence ρ < 0 and 0 points. Coincident centres give ρ = 0 and 0 points.
- B = 1/(2·⌈∛n⌉) using an exact integer cube root (Q2). R = (4√2·n)^(−1/3) (Q3). Both are rounded to 12 decimals.
  - For the 15 official n, both values are embedded as exact decimal strings, precomputed with Python `Decimal`.
  - For any other n the checker uses the same formulas in long double.
- The special rule for R ≤ B + 1e-15 is implemented but never applies.
- O(n²) is far too slow for n near 10⁶ (the statement's theoretical limit), but the official tests have n ≤ 4096. No reference file is used.

## 83: completely multiplicative function
- Expected output: exactly n tokens, each `1` or `-1`.
- Validity: f(1) = 1, and f(i) = f(p)·f(i/p) for p the smallest prime factor of i (computed with a sieve). This is equivalent to complete multiplicativity. If f(1) = −1 the output is invalid, since a completely multiplicative function with |f| = 1 must have f(1) = 1.
- R = 7 (Q4), read from `ref/1.ref` with the same value embedded as a fallback. I confirmed that the described function (f(3) = −1, f(p) = +1 for p ≡ 1 mod 3, f(p) = −1 for p ≡ 2 mod 3) has a maximum |prefix sum| of 7 up to 10⁶. That function scores exactly 60.

## 111: distinct-XOR set
- Expected output: m in [0, n], then m distinct integers in [1, n], with all pairwise XORs distinct.
- Pairwise XORs are checked with a 2^bits bitset, where bits is the bit length of n.
- If m(m−1)/2 exceeds 2^bits − 1, distinct XORs are impossible by pigeonhole, so the output is rejected before its elements are read.
- Sets smaller than ⌊√(n/2)⌋ are not rejected; they score 60·X/R (Q7). m = 0 is valid and scores 0.
- R in test order is 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294 (Q5).
- For testing I built a valid 2048-element set (pairs (x, x³) over GF(2¹¹), XOR-shifted into [1, n]). It scores exactly 60 where R = 2048.

## 183: maximum independent set
- Expected output: exactly N tokens, each `0` or `1`.
- Every input edge is checked; repeated edges are harmless. The official inputs contain no self-loops; if one appeared it would be ignored, since the statement only constrains pairs of distinct vertices.
- R in test order is 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 (Q8).

## 205: bracket transformations
- Expected output: Q in [0, 3n], then exactly Q pairs (op, x). Op 5 and op 6 may each be used at most twice.
- The sequence is simulated in an implicit treap that stores, for each subtree, its size, sum and minimum prefix. Bracket matching and every rewrite take O(log n).
- Positions are 0-indexed in the current string:
  - Op 5 inserts "()" so its '(' lands at index x, with 0 ≤ x ≤ current length.
  - Op 6 requires "()" at positions x and x+1.
  - Ops 1–4 need x to be the '(' that starts the pattern. A, B and C are then uniquely determined by bracket matching, and a mismatching pattern is invalid. All four ops rewrite the matched span to ((A)B)(C).
- The final string must equal s2 exactly. Q = 0 is valid only if s1 = s2, and then scores 100.
- Testing: I compared the checker on 800 random cases with a brute-force simulator that finds A, B and C by enumerating every split. Worst-case run time with Q = 3n = 300,000 is 1.9 s.
- No reference file is used; the reference values a = 1.9n and the band (3n − Q)/(1.1n) are computed from n.

## 207: sorting against Jerry
- Expected output: R in [0, M], then exactly R pairs (u, v) with 0 ≤ u, v < N, then V.
- Each round applies Jerry's swap first, then the contestant's swap. The array must be sorted at the end.
- V must equal R·Σ|u−v| exactly, compared in 128-bit arithmetic. Any mismatch is invalid, even if the swaps sort the array (Q14). V must be printed as a non-negative plain integer.
- B = 3.3e15 and H = 1e13 on all tests (Q6), taken from the reference file with the same constants as fallback. A valid V = 0 scores 100.

## 229: LIS after ten range additions
- Expected output: the claimed length, then exactly 10 triples with 1 ≤ l ≤ r ≤ n and |d| ≤ x. Fewer than 10 operations is invalid (Q15), as is `-0`.
- The operations are applied with a difference array in 64-bit arithmetic, and the strict LIS is computed by patience sorting.
- The claim must equal the true LIS exactly. Any mismatch, higher or lower, scores 0 (Q9). The reference a = 0.6n is computed from n, so no reference file is used.

## 247: A_i/A_j operations
- The first token is matched case-insensitively against yes/no; anything else scores 0 (Q20).
- A No:
  - on an impossible instance (tests 11–15) scores 100;
  - on any other test scores 0;
  - scores 0 if anything except whitespace follows it.
- A Yes on tests 11–15 scores 0. These five tests have sum(A) ≠ sum(B), which is consistent with them being impossible.
- After Yes: M, then exactly M pairs with 1 ≤ i < j ≤ N. The operations are simulated in 64-bit arithmetic with no bounds on intermediate values, and the result must equal B.
- m_std in test order is 649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, then 5 impossible tests, then 147, 503, 18, 43, 2944 (Q10).
- If M ≥ 2·m_std, the checker prints 0 without reading the operations, because 0 is the score whether or not they are valid. M = 0 is valid only if A = B, and then scores 100.
- The m_std = 0 rule is implemented but unused.
- The fallback table `stored247.h` is keyed by an input hash and is generated by `tools/gen_refs.py`.

## Testing summary
`tools/t/` contains the harness and per-problem tests.
- Random brute-force cross-checks against independent Python validators: 27, 42 (polygon-clipping intersection area), 48, 111, 205, 229, 247.
- Hand-made edge cases: format errors, tolerance boundaries (1e-7 for 42, 1e-12 for 48), wrong counts, trailing garbage.
- Valid full-size outputs for the official tests where I could construct them. The exception is 205: no solver for the real s1 → s2 instances, so its full-size timing used s2 regenerated from 3n random valid operations on the real s1.
- A fuzz run of every checker against random, truncated, mutated and binary outputs, a missing output file and a sparse file over 1 GiB. No crashes, every run printed a `POINTS` line, and the slowest official-size run took 1.9 s.
