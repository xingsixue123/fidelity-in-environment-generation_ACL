# Checker decisions

All checkers read the three specified paths, write a final `POINTS x` line, and reject missing, extra, malformed, or nonfinite output. Whitespace is free. Integers use decimal notation (an optional leading `+` is accepted); real numbers use C/C++ `strtod` syntax. Scores are points in `[0,100]`, without premature rounding. Output files are capped at 64 MiB (32 MiB for problem 205), which exceeds the largest legal output needed on the supplied tests. The checkers use only the supplied test input and the numeric `.ref` file. `generate_refs.py` documents and regenerates all reference files from the local tests. The absent organizer comparison/answer files prevent exact reproduction of their reference values; the locally generated values below are explicit replacements. This affects score calibration, not feasibility checks.

## 27

No reference file. Coordinates must be distinct and in bounds. A pair of rows may occur together in at most one column (or symmetrically for columns), which detects every forbidden rectangle. `U` is computed from the stated formula in long double and floored. `k=0` receives 0; the lower band is used at exactly 60.

## 42

Angles must be in `[0,180)`, and containment uses the stated absolute `1e-7` allowance. Nonoverlap uses the four separating axes of the two rotated squares: penetration deeper than `1e-7` is rejected, and touching is accepted. A sweep over centers checks every pair close enough to overlap. For square `n`, the exact target rule is applied after geometry validation. The stored `s(n)` values were absent. For non-square `n`, the reference is the feasible unit-grid side `ceil(sqrt(n))` for `n<=100`, recursively doubled at `ceil(n/4)` for larger `n`, exactly following the specified recurrence. This is an imperfect substitute for the missing recorded comparisons, especially for small nonsquare packings.

## 48

Exactly `n` coordinate triples are required. Coordinates up to `1e-12` outside a face are accepted as specified; the radius is still calculated from the original coordinates. Pair distances use double precision and all `n(n-1)/2` pairs. The missing baseline and comparison are replaced with constructible values: `B=1/(2(k+1))` from a coarse cubic grid (`k=ceil(cuberoot(n))`), and `R` is the larger of `1/(2k)` from a finer grid and `1/(2+sqrt(2)q)` from an even-parity cubic lattice with enough points. These are valid packing radii, though they need not match the organizer's stored values.

## 83

The output must be exactly `n` integers, each `+1` or `-1`. Complete multiplicativity is checked using the smallest prime factor of every integer, including `f(1)=1`. The absent comparison function is replaced by the Liouville function (`f(p)=-1` for every prime); its maximum absolute prefix sum, computed over the supplied `n=10^6` test, is stored as `R=1253`. This is a valid comparison function, not necessarily the original one.

## 111

The first integer is the exact number of following elements. The stated minimum size, distinctness, range, and distinct unordered-pair XORs are all enforced. Reference sizes come from validated XOR Sidon sets given by the graph of `x -> x^3` over `GF(2^11)` or `GF(2^12)`, translated by XOR 1 and restricted to `[1,n]`; the larger eligible set is used. The generator checks every pair XOR for uniqueness. These valid references may differ from the missing stored sets. The sample's `1 2 3 4` is valid.

## 183

Exactly `N` binary flags are required. Every input edge, including duplicates, is checked. `R` is the size of a valid deterministic independent set formed by visiting vertices in ascending original degree (then vertex number) and choosing every unblocked vertex. It replaces the absent positive stored reference and is not an optimum claim.

## 205

Exactly `Q` operation lines are required, with `0<=Q<=3n`. Insertion and removal each have a limit of two; removal position denotes the opening bracket of an adjacent `()`. For operations 1–4, the matching parentheses uniquely determine the possibly empty `A`, `B`, and `C` at the supplied zero-based position. An implicit treap applies the literal rewrite and compares the entire final string with `s2`. `Q=0` earns 100 only when the initial string already equals the target. No reference file is used.

## 207

The claimed `V` must equal `R * sum(abs(u-v))` exactly, and the complete Jerry/contestant swap simulation must end sorted. `R=0` is accepted if the starting permutation is sorted. The missing `B,H` are replaced by two feasible constructions: sort the permutation after Jerry's first `M` swaps for baseline `B`, and after the first `min(M,N)` swaps for comparison `H`; correction swaps are mapped back through the remaining Jerry swaps. On the supplied cases the baseline exceeds the comparison. This comparison is a reproducible feasible value, not a proven `best_value`, so score calibration is imperfect. Zero cost receives 100 after validation.

## 229

Exactly ten valid interval additions are required. Range additions are accumulated with a difference array in 64-bit integers, and the actual strictly increasing LIS is calculated in `O(n log n)`. The claimed first-line length must equal that LIS; a smaller or larger claim is invalid. No reference file is used.

## 247

`No` is correct exactly when the target is unreachable. For `N>=3`, reachability is equivalent to equal sums: words of the allowed reflections realize a unit transfer between any two coordinates, and thus any equal-sum target. For `N=2`, only the initial vector and its one-step reflection are reachable. For `Yes`, every operation is simulated simultaneously from the old pair of values, and the final vector must equal `B`. The absent `m_std` is replaced by the length of a validated constructive sequence of unit transfers generated in `generate_refs.py`; this may be much longer than the organizer's standard solution. `m=0` earns 100 after validation, and a positive count earns 0 when the reference is zero. A correct `No` earns 100.

The `1..100` value restriction is stated for the input; intermediate values may be any integers, because no output-state bound is specified.

## Verification

`selftest.py` exercises every checker with valid and invalid outputs, including the supplied large cases for 83 and 207, the 205 sample and all four main rewrite forms, and a constructive 247 sequence. Additional checks covered 50 randomized valid patterns per 205 rewrite, `n=100000` for a zero-operation 205 case, and a 100000-square grid for 42. All passed with `g++ -O2 -std=gnu++17` builds.
