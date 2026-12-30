# Checker decisions

All 10 problems have a working checker (`checkers/<id>/check.cpp`, C++17, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`). None is a placeholder. The items I could not verify myself are
listed at the end ("Limits of verification").

## Layout

```
checkers/<id>/check.cpp     the checker
checkers/<id>/common.h      shared parsing/scoring helpers (copy of tools/common.h)
checkers/<id>/table.h       built-in copy of the reference values (111 183 207 247 42 48 83 only)
checkers/<id>/ref/<case>.ref reference values (same 7 problems; 27, 205, 229 need none)
tools/                      build script, reference generator (gen_refs.py), generators and test suites
```

`tools/gen_refs.py` is the single source of the reference values (they are the owner's recorded values, see
below); it writes both `ref/*.ref` and `table.h`. `tools/build.sh` copies `common.h` and builds.

## Conventions shared by all checkers

* **Argument order** `check <input> <contestant output> <ref>`. Missing/unreadable output file => 0 points.
* **Last stdout line** is always `POINTS <x>`; one diagnostic line precedes it (`valid: ...` or `invalid: <reason>`).
  `x` is clamped to [0,100] and printed with **10 decimals** (the owner: ratio = x/100 with twelve decimals,
  "points to ten decimals"). Nothing is rounded to integers. Exit code is always 0.
* **Token stream** (owner answers 11/12): the output is read as whitespace separated tokens (space, tab, LF, CR, VT, FF);
  line layout is not enforced, CRLF is accepted. Only whitespace may follow the last required token; any other
  trailing byte (including a NUL or a BOM) => 0. An output that ends early => 0.
* **Integer tokens**: `-?(0|[1-9][0-9]*)` only. `+5`, `007`, `-0`, `5.0`, `1e3` are format errors => 0. Tokens
  with more than 18 digits are out of range (every legal value is far smaller).
* **Real tokens** (42, 48; owner answer 17): `[+-]? (digits [. digits*] | . digits) ([eE][+-]?digits)?`. Leading zeros and
  `5.` / `.5` are accepted; hex floats, `inf`, `nan`, `1,5`, `1e`, `.` are errors; a value that overflows to infinity
  is rejected (non-finite). Tokens longer than ~4200 characters are rejected.
* **Streaming**: contestant output is never loaded into memory; it is read in 1 MiB blocks and the checker stops at
  the first violation. There is no output-size limit for validity (owner left it to me, answer 18) because streaming
  makes size harmless; the only guard is a hard cap of 2 GiB consumed bytes (about 2 s of CPU), beyond which the
  output is treated as invalid. A 300 MB all-whitespace file takes 0.3 s.
* **Where the reference values come from** (answer 19: ref files may be readable by contestants, so I put **only
  scalar thresholds** in them - never a construction or solution; the worst a reader learns is the 60-point level).
  Priority: (1) the copy compiled into the checker (`table.h`), keyed by an FNV-1a fingerprint of the exact input
  bytes; (2) the ref file. So a missing, misrouted or modified ref file cannot change the score of a known test; for an
  input unknown to the table the ref file is used. If both exist and differ, the checker prints a `note:` line and uses
  the built-in value. If neither is usable the score is 0 with the message `no usable reference value`.
  Cases are ordered **numerically by file name** (1,2,...,10,11,...) when I apply the owner's per-test lists.
* **Band boundaries**: all formulas are continuous at the 60-point reference, so floating error at the boundary is
  irrelevant; where an exact integer test exists (205: `10Q >= 19n`; 27 via exact integer square roots) I use it.
* **Time/memory** (measured): on the official inputs and on valid outputs of realistic size every checker needs <= 0.05 s and <= 31 MB peak, except
  205 on a maximum-size instance (n=1e5, Q=3e5): 0.7 s and 10 MB. No checker writes files.

## 27 - rectangle-free grid set (no ref)

* Output: `k` in [0, n*m], then `k` pairs `(r,c)` with 1<=r<=n, 1<=c<=m, all distinct. Anything else => 0. `k=0` is valid
  and scores 0 (no zero exception).
* Rectangle test: points are grouped by the longer dimension and every pair of positions in the shorter dimension may
  occur at most once (at most C(min(n,m),2) pairs, early exit), which is equivalent to "no two rows share two columns".
* `U = min(m + isqrt(n^2 m), n + isqrt(m^2 n), n*m)` = floor of the statement's expression, computed with exact integer
  square roots. `L(x)=100*min(1,x/(1.5U))`, `a=0.9U`; `P=L` if `L<=60`, else `min(100, 60+ln(x/a))`.

## 42 - unit squares in a square (ref: `s(n)`)

* `s(n)`: the owner's 15 recorded values (answer 1) for m in {5,10,17,19,26,28,29,44,55,66,67,68,74,85,89}; for
  n>100 `s(n)=2*s(ceil(n/4))` repeatedly (gen_refs.py asserts the recursion lands on a recorded value; it does for all 20
  tests, e.g. s(75592)=32*s(74)=288). Stored as the shortest round-tripping decimal.
* **Square n**: no reference; 100 if `L <= sqrt(n)+1e-12`, else 0 (after the validity checks). No test is a perfect square.
* The score uses the **claimed** `L` (first token), which must be finite and > 0, and every square must fit in `[0,L]^2`.
  Claims with `L > 1e12` are rejected as unverifiable (such a value is worth < 1e-8 points anyway).
* Angle must satisfy `0 <= a < 180` strictly (a=-0 is fine).
* Containment (answer 13): the axis-aligned bounding box of each square, half-extent `(|cos|+|sin|)/2`, may stick out of
  `[0,L]` by at most 1e-7 on each side.
* Overlap (answer 13): separating axis test on the 4 edge normals; a pair is accepted if on **at least one** axis the
  projected intervals overlap by at most 1e-7 (closed form `hA + hB - |d.a| <= 1e-7`; for unit squares this equals the
  interval-intersection length at the threshold, and I cross-checked against a vertex-based implementation on thousands of
  near-touching pairs around 1e-7). Broad phase: grid with cell 1.5 and a circumscribed-circle prefilter (centre distance^2 >
  2+1e-6 cannot overlap). Exactly `n` triples must follow `L`.
* Score: `P=60*s/L` if `L>=s`, else `min(100, 60+ln(s/L))`.

## 48 - spheres in the unit cube (ref: `B R`)

* `B = 1/(2*ceil(n^(1/3)))` with an exact integer cube-root ceiling, `R = (4*sqrt(2)*n)^(-1/3)` (answers 2, 3); both rounded to
  **12 decimals** and stored as those decimal strings (the rounded value is the one used). Generated with 60-digit decimal
  arithmetic; reproduces all of the owner's examples (0.166666666667 for n=13/24, 0.445449359070 for n=2, 0.280615512077 for
  n=8, 0.035076939010 for n=4096).
* Exactly `3n` real tokens. A coordinate is rejected if it is outside `[-1e-12, 1+1e-12]`. `rho = min(0.5*min pair distance,
  min distance of a centre to a face)`; a centre at -1e-12 gives a (tiny) negative face distance, hence `rho<=0` and 0 points.
  Identical points give `rho=0` (valid, 0 points).
* `P = 60*max(0,(rho-B)/(R-B))` if that is <= 60, else `min(100, 60+ln(rho/R))`. The special rule for `R <= B+1e-15` is implemented
  exactly as written (60 if `rho+1e-18 >= R`, else 0) but never triggers on these tests (R > B always).
  Consequence worth knowing: a cubic grid gives `rho = B` and therefore 0 points, as the owner intended.
* Minimum distance by a sweep over x (O(n^2) worst case; n <= 4096 in the official tests).

## 83 - completely multiplicative +-1 function (ref: `R = 7`)

* Exactly `n` (=10^6, read from the input) tokens, each `1` or `-1` (`0`, `+1`, `01`, ... => 0).
* Completely multiplicative <=> `f(1)=1` and `f(i)=f(p)*f(i/p)` for the smallest prime factor `p` of every `i>=2` (induction);
  checked with a linear sieve. Violations => 0 (also if only `f(1)` is wrong).
* `M = max_k |sum_{i<=k} f(i)|`, `P=60*R/M` if `M>=R`, else `min(100, 60+ln(R/M))`.
* Sanity check of the owner's R: the described function (f(3)=-1, f(p)=+1 for p=1 mod 3, f(p)=-1 for p=2 mod 3) gives
  M=7 on n=10^6 (60.0 points); the f(3)=+1 variant gives 13; Liouville gives 1253.

## 111 - distinct pairwise XOR set (ref: `R`)

* `R` per test (answer 5): 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294 for cases 1..10.
* Valid set (answer 7): `m` in [0,n], exactly `m` distinct integers in [1,n], all pairwise XORs distinct. **No minimum size**
  (`floor(sqrt(n/2))` is not enforced): any valid set scores `60*X/R` with the log bonus above R. Duplicate XORs are detected incrementally
  with a bitmap, so a bad set is rejected after at most ~5800 elements (a valid set cannot be larger, XORs are < 2^24).
  `m=0` is valid and scores 0.
* Plausibility of the owner's R: the set `{(x,x^3) : x in GF(2^t)}` xor-translated reaches 2048 for n=2^22 and 2405 for
  n=9847922 (owner: 2404); my own tests use it.

## 183 - maximum independent set (ref: `R`)

* `R` per test (answer 8): 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512 (cases that share N share R, consistent).
* Exactly `N` tokens, each `0` or `1`. The edge list of the input is streamed after the output has been read; any edge with both ends
  selected => 0. Self-loops would be ignored (statement: pairs of *distinct* vertices; there are none in the inputs). Duplicate edges are harmless.
* `P = 60*K/R` if `K<=R`, else `min(100, 60+ln(K/R))`; `K=0` scores 0.

## 205 - parenthesis transformation (no ref)

* Reference is `a = 1.9n`; `P = 600*(3n-Q)/(11n)` (= `60*(3n-Q)/(1.1n)`) when `Q >= 1.9n`, else `min(100, 60+ln(1.9n/Q))`; `Q=0` (valid only if
  `s1==s2`) scores 100.
* Output: `Q` in [0,3n] (more => 0), then exactly `Q` pairs `op x`, `op` in 1..6. Fewer/more pairs => 0.
* Semantics I implemented: ops 1-4 apply to the pattern starting at `x` (`s[x]` must be `(`). A, B, C are *uniquely* determined by the nesting
  structure, so no alternative decomposition exists; the pattern must fit exactly as written (all required blocks present), otherwise the operation is
  invalid and the whole output scores 0. The result is always `((A)B)(C)`. Op 5: `x` in `[0, len]` (inserting at the end is allowed, as in the
  statement's example), the new `()` starts at index x. Op 6: `s[x..x+1]` must be `()`. Ops 5 and 6 at most 2 times each (a third use => 0).
  The sequence stays balanced after every operation, so no intermediate validity check is needed; the final string must equal `s2` exactly.
* Implementation: implicit treap with (size, sum, min-prefix) so match queries and the local re-orderings are O(log n); ops 1-4 are executed
  as re-ordering of at most 9 pieces. Validated against an independent string-based simulator (brute force) on random walks of valid operations and mutated
  operation lists (several thousand cases per seed, 4+ seeds, n up to 10, 0 mismatches), the statement's sample, and a max-size run (n=1e5, Q=3e5).

## 207 - Efficient Sorting (ref: `B H` = `3300000000000000 10000000000000`)

* `B=3.3e15`, `H=1e13` on all three tests (answer 6).
* Output: `R` in [0,M], `R` pairs `u v` in [0,N), then `V`. Jerry's k-th swap is applied before our k-th swap; only the first `R` Jerry swaps happen.
  The array must be the identity afterwards, and the printed `V` must equal `R * sum|u-v|` exactly (answer 14; compared in 128-bit; a mismatch => 0 even
  if the swaps sort). Dummy swaps (`u=v`) are allowed.
* `V=0` (valid) => 100. Else `P_low = 60*max(0,(B-V)/(B-H))`; if `P_low<=60` that is the score, else `min(100, 60+ln(H/V))`.
* Checked with a constructive solver (IOI-2015-"Sorting" style) on the three real inputs (valid, V ~ 2.2e15, about 19.6 points) and against a brute-force simulator.

## 229 - LIS after ten range additions (no ref)

* Tokens: the claimed length, then exactly 10 triples `l r d` with `1<=l<=r<=n`, `-x<=d<=x` (d=0 allowed; fewer than 10 => 0, answer 15).
* The first number must equal the **true** strict LIS of the sequence after the ten additions; any mismatch (higher or lower) => 0 (answer 9).
  Values after the additions may be <= 0 or > 1e9 (no bound in the statement); int64 arithmetic with a difference array, O(n log n) patience LIS.
* `P_low=100*len/n`; if `<=60` that is the score, else `min(100, 60+ln(len/(0.6n)))`.

## 247 - swap-and-shift operations (ref: `NO` or `m_std`)

* `m_std` per case (answer 10): cases 1-10: 649 913 1074 1255 1228 1105 805 1024 1104 982; cases 11-15: impossible (`NO`); cases 16-20: 147 503 18 43 2944.
  I verified independently that cases 11-15 are impossible: the operation preserves `sum(A)` and their sums differ (e.g. 5230 vs 4802).
* First token `Yes`/`No`, **case-insensitive** (answer 20); anything else => 0. `No`: 100 if the instance is impossible, else 0; nothing may follow it.
  `Yes` on an impossible instance => 0.
* `Yes` is followed by `M` and `M` pairs `i j` with `1<=i<j<=N` (strict). The operation `A_i <- A_j-1, A_j <- A_i+1` is simulated with 64-bit integers
  (no range restriction on intermediate values); the final A must equal B.
* Score: `M=0` valid => 100; `P_low=60*max(0,(2m_std-M)/m_std)`; `<=60` is the score, else `min(100, 60+ln(m_std/M))`. If `m_std=0` a positive count scores 0.
  Because `M >= 2*m_std` always scores 0 (valid or not), the checker stops there without reading further, so absurdly long lists cost nothing; this
  does not change any score.

## Limits of verification (what I could not check myself)

* The owner's reference numbers (R for 111/183, m_std for 247, s(m) for 42, R=7 for 83, B/H for 207) are used as given. Independent plausibility checks
  that passed: 83 (M=7 reproduced), 111 (my XOR-Sidon construction matches 2048/2404), 183 (equal N <=> equal R), 247 (cases 11-15 really impossible),
  48 (all quoted example values reproduced), 42 (every test's n reduces to a recorded value).
* For the 15 feasible 247 cases I did not construct solutions (no solver); feasibility of those instances is taken from the owner's `m_std` list.
* The per-test lists are matched to cases by numeric file name order, as the owner phrased them "in test order".
* 48 uses an O(n^2)-worst-case sweep; fine for the official n <= 4096, not meant for n ~ 10^6.
* 42 rejects `L > 1e12` (unverifiable in double precision; worth < 1e-8 points).

## Testing done (tools/)

Brute-force cross-checks (thousands of random cases per problem incl. mutated/invalid outputs, several seeds) for 27, 42, 48, 111, 183, 205, 207, 229, 247;
83 was tested on the real n=1e6 with the owner's function, Liouville, the f(3)=+1 variant and ten malformed variants; real-size runs on the official inputs with constructed valid outputs; format-strictness tests
(CRLF, tabs, `+`, leading zeros, `-0`, trailing text, NUL, BOM, huge tokens, 300 MB of whitespace); 3600 fuzz runs and the brute-force suites under
AddressSanitizer + UBSan with no findings.
