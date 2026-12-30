# Checker decisions

Layout: `checkers/<id>/check.cpp` (C++17), `checkers/<id>/common.h` (shared helper header, identical copy in every
directory, master copy in `src/common.h`), `checkers/<id>/ref/<case>.ref` (reference data, see per problem).
`build.sh` copies the header and compiles; `src/gen_refs.py <input_dir>` regenerates every `.ref` file.
All 10 problems have a checker; none is knowingly imperfect (see "Not verifiable by me" at the end).

## Rules shared by all checkers (from the owner's answers)

* **Token stream.** The contestant output is read as whitespace-separated tokens (space, tab, `\n`, `\r`, `\v`, `\f`);
  line layout is never enforced, CRLF is fine.
* **Integers** are `-?[0-9]+` with no `+`, no leading zeros (except the single token `0`), no `-0`; at most 18 digits
  (every legal value in every problem is far below 1e18, so longer tokens are "out of range" = invalid).
* **Reals (42, 48)**: `[+-]? (digits [. digits*] | . digits) ([eE] [+-]? digits)?`, parsed with `strtod`, must be finite.
  Hex floats, `inf`, `nan`, `1e`, a lone `.`, etc. are format errors. `1e400` overflows to inf and is rejected.
  Signs and leading zeros are allowed for reals. Underflow to 0 is accepted. Tokens longer than 512 characters are invalid.
* **Trailing content**: after the last required token only whitespace may follow, otherwise 0 (every problem).
* **Invalid or infeasible = 0 points**; a missing/unreadable output file = 0.
* **Output printing**: diagnostics line, then `POINTS x` with x printed as `%.10f` (the ratio points/100 with
  12 decimals = points to 10 decimals; never rounded further). x is clamped to [0,100], NaN -> 0.
* **Size cap (Q18, my judgement)**: the reader consumes at most 256 MiB of output; more than that is treated as invalid.
  The largest legitimate output of any problem is ~10 MB, so no valid answer can be affected. Together with the
  token-length limits this means no output can make a checker slow or memory hungry (streaming reader, nothing is
  buffered beyond what the problem's own sizes allow). Early exits (e.g. 247 with `m >= 2*m_std`) never read further.
* **Reference files (Q19, my judgement)**: I assumed nothing about their secrecy. They only contain the stored reference
  numbers (the 60-point level), never anything that helps *produce* an answer. As a safety net every checker that
  needs a stored number has the same numbers embedded and falls back to them if the passed reference file is
  empty/missing/garbled (111: keyed by n; 183: keyed by (N,M); 247: keyed by (N, hash of A and B); 42/48: computed
  from n; 83 and 207: constants). I verified that ref-file values and fallback values agree on all official inputs.
* **"Test order"** in the owner's lists (111, 183, 247) is the numeric order of the case names `1.in, 2.in, ..., N.in`
  (not the lexicographic directory listing). Evidence: for 183 the equal-N tests (1,2 / 3,4 / 9,10) get equal R only
  under numeric order; for 247 the five "impossible" slots land exactly on tests 11-15, which are precisely the
  inputs with sum(A) != sum(B) (an invariant of the operation); for 111 the two larger R go with the two largest n.
* Scoring is computed in `double`; the formulas are implemented literally as in each statement (lower band
  continuous with the log band at x = reference, `min(100, ...)` cap).

## 27 - rectangle-free points in an n x m grid
* Reference: none stored; `U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m))`, `a = 0.9U`, `L = 100*min(1,max(0,k/(1.5U)))`,
  `P = L` if `L<=60` else `min(100, 60+ln(k/a))`.
* Valid: `0<=k<=n*m`, exactly k pairs, all in range and distinct, no rectangle. Rectangle test: lines along the longer
  side, pairs of coordinates along the shorter side recorded in an S x S table; first repeated pair = rectangle
  (work is bounded by S^2/2 because of the early exit). `k = 0` is valid and scores 0.

## 42 - unit squares in a square container
* Reference: `s(n)` = owner's recorded values for the 15 listed m, `2*s(ceil(n/4))` repeated until a recorded m is
  reached (all 20 official n reduce to a recorded m; e.g. 1780 -> 445 -> 112 -> 28, so s = 8*s(28)). Stored in
  `ref/<case>.ref` with 17 significant digits. For a perfect-square n the ref says `SQUARE`: valid and
  `L <= sqrt(n)+1e-12` -> 100, otherwise 0 (no official test is a square; implemented and tested anyway).
  n outside the table that cannot be reduced (not on the official tests) falls back to `ceil(sqrt(n))`.
* Score uses the **claimed** L (the statement defines x as the container side). `P = 60*s/L` if `L>=s`, else
  `min(100, 60+ln(s/L))`.
* Validity: L finite and > 0; every angle in `[0,180)` (strict, no tolerance); containment = each square's axis-aligned
  bounding box (half extent `(|cos|+|sin|)/2`) inside `[-1e-7, L+1e-7]` in both axes; non-overlap = for every pair the
  SAT penetration depth (min over the 4 edge normals of `hA+hB-|d.axis|`) must be `<= 1e-7` on at least one axis.
  Broad phase: hash grid with 1.5 cells, sorted vector of cells, early exit at the first overlap, so adversarial
  inputs (all squares equal, n = 100000) finish in milliseconds.
* A claimed `L > 1e18` is scored 0 without checking (the true score would be < 1e-13, printed as 0.0000000000), this
  keeps the cell indices exact.
* Cross-checked the SAT test against an independent polygon-clipping oracle on 6000 random square pairs (no disagreement).

## 48 - spheres in a cube
* Reference: `B = round12(1/(2*ceil(n^(1/3))))` (exact integer cube root), `R = round12((4*sqrt(2)*n)^(-1/3))`; both
  stored rounded to 12 decimals in the ref file (e.g. n=2: 0.25 / 0.445449359070; n=4096: 0.03125 / 0.035076939010) and
  the rounded values are used. If `R <= B+1e-15` the special rule (60 if `rho+1e-18>=R`, else 0) is implemented but never fires.
* Exactly n triples; coordinates must lie in `[-1e-12, 1+1e-12]` (absolute tolerance 1e-12, as in the statement);
  `rho = min(0.5*min pair distance, min distance to faces)`, clamped at 0. `P = 60*max(0,(rho-B)/(R-B))`, log branch
  `min(100, 60+ln(rho/R))` above R. O(n^2) pair scan (n <= 4096 officially; a grid-based variant is used only for
  n > 40000 and was cross-checked against the O(n^2) code on random sets but is never exercised by the official tests).

## 83 - completely multiplicative +-1 function
* Reference R = 7 (owner). I re-computed the stored comparison function described by the owner
  (f(3)=-1, f(p)=+1 for p=1 mod 3, f(p)=-1 for p=2 mod 3, completely multiplicative): its max |prefix sum| up to 1e6 is
  exactly 7, matching the owner (the f(3)=+1 variant gives 13, Liouville 1253).
* Tokens must be exactly `1` or `-1` (so `+1`, `2`, `0`, `1.0` are invalid); exactly n tokens; `f(1)=1`; complete
  multiplicativity verified through the smallest prime factor: `f(i) = f(spf(i)) * f(i/spf(i))` for all i>=2 (equivalent
  to f(ab)=f(a)f(b) for all a,b). `P = 60*R/M` for `M>=R`, else `min(100, 60+ln(R/M))` (M >= 1 always).

## 111 - distinct pairwise XOR set
* Reference R: owner's stored sizes in test order 2048,2048,2048,2048,2404,2048,2048,2048,2048,2294.
* Output: `m` then exactly m integers in [1,n], pairwise distinct, all pairwise XORs distinct. `m > n`, or
  `m(m-1)/2 > 2^bits(n)-1` (pigeonhole: certainly a repeated XOR, avoids reading further), is invalid.
  The `|S| >= floor(sqrt(n/2))` requirement is **not** enforced (owner Q7): any valid set scores `60*X/R`
  with the log bonus above R. `m = 0` is valid and scores 0.
* Verified with a real Sidon set of 2048 elements for n = 2^22 (x, x^3 over GF(2^11), xor 1): valid, 60 points.

## 183 - maximum independent set
* Reference R: owner's stored sizes in test order 4200,4200,4154,4154,3000,1830,1599,3475,3512,3512.
* Exactly N tokens each exactly `0` or `1`; every input edge with both endpoints selected is invalid (self-loops in the
  input, which the statement excludes, are ignored). `P = 60*K/R` for K<=R else `min(100, 60+ln(K/R))`; K = 0 scores 0.

## 205 - parenthesis transformation
* No stored reference: `a = 1.9n`; `P_low = 60*max(0,(3n-Q)/(1.1n))`; `Q = 0` (only valid when s1 == s2) -> 100; otherwise
  `P = P_low` if `P_low<=60` else `min(100, 60+ln(1.9n/Q))`.
* Valid: `0 <= Q <= 3n` (checked before reading ops), exactly Q `(op, x)` pairs, op in 1..6, op 5 and op 6 at most twice
  each, final string == s2. Position semantics (0-indexed, in the *current* string): ops 1-4 need the pattern's first
  characters at x (`(((`, `((` + `(` right after the first inner group, `(` followed by `((` after its group, `(` `(`
  `(` chain of three groups) - A, B, C are determined by bracket matching, so a pattern either exists at x or not;
  op 5 inserts `()` at 0..len; op 6 needs `()` at x. No-op padding is not accepted; ops that do not match = invalid.
* The string is simulated with an implicit treap (augmented with sum/min-prefix for bracket matching), O(log n) per op:
  300k ops on n = 100000 take 0.5 s. The four rewrites were derived by hand and then differentially tested
  against an independent, literal "parse A,B,C and rebuild" Python implementation on thousands of random valid and
  invalid op sequences (all six ops, random bad positions, count limits, wrong final string): identical verdicts.

## 207 - Efficient Sorting game
* Reference file: `B H` = `3300000000000000 10000000000000` on all three tests (owner); `V=0` -> 100 (valid);
  `P_low = 60*max(0,(B-V)/(B-H))`; if `V < H` then `min(100, 60+ln(H/V))`, else `P_low`.
* Valid: `0 <= R <= M`; exactly R swap pairs with `0 <= u,v < N`; then V. Jerry's k-th swap is applied before my k-th swap;
  final array must be the identity; printed V must equal `R * sum|u-v|` exactly (computed in 128-bit), otherwise 0
  (owner Q14). Dummy swaps (`u = v`) are allowed. Verified with an independent solver (binary search on R + cycle
  decomposition by value) on the 3 official inputs and on the statement example (V=21).

## 229 - LIS after ten range additions
* Reference: none (`a = 0.6n`). Exactly 10 operations are required (fewer = 0, more = trailing garbage = 0);
  `1<=l<=r<=n`, `-x<=d<=x`; the first line must equal the true strict LIS of the modified sequence (any mismatch = 0).
  Final values can leave [1,1e9] (nothing in the statement forbids it). `P_low = 100*len/n`; above 60 it becomes
  `min(100, 60+ln(len/(0.6n)))`. Differentially tested against a brute-force LIS on 400 random cases.

## 247 - A_i <- A_j - 1, A_j <- A_i + 1
* Reference file: `m_std` (owner's list: 649,913,1074,1255,1228,1105,805,1024,1104,982 | tests 11-15 impossible |
  147,503,18,43,2944) or the word `IMPOSSIBLE`.
* First token compared case-insensitively with `yes`/`no` (anything else = 0). `No`: 100 on an impossible instance,
  0 on a feasible one; `Yes` on an impossible instance = 0. `Yes`: count M >= 0, then M pairs with `1 <= i < j <= N`
  (strict), simulated simultaneously as in the statement (intermediate values are unrestricted); final A must equal B.
  `P_low = 60*max(0,(2m_std-m)/m_std)`, `m < m_std` -> `min(100, 60+ln(m_std/m))`; `m = 0` (valid only if A == B) -> 100;
  if `m_std = 0` any positive count = 0. Because `m >= 2*m_std` always scores 0, such outputs are scored 0 without
  reading the operations.
* The impossible instances were checked: tests 11-15 are exactly the ones with `sum(A) != sum(B)`.

## Not verifiable by me (taken from the owner as given)
* The stored numbers (111 R, 183 R, 247 m_std, 42 s(m), 207 B/H, 48 formulas) are used exactly as supplied; I could only
  confirm internal consistency (83's R=7 reproduced; 42's s(5) is reachable by the classic 2+1/sqrt2 packing which the
  checker accepts; 111's 2048 is attainable; 247's impossible set matches the sum invariant). I did not construct 247
  solutions of m_std operations, 183 independent sets of size R (the official tests look like planted-set instances),
  or 111 sets of size 2404/2294.
