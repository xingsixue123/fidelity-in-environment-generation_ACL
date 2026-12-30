# DECISIONS – hidden grader for P000 … P135

`verifier.py` is self-contained (stdlib only, no data files). `selftests/` holds the scripts used to check it
(`selftest_examples.py` replays the 60 graded example submissions: **60/60 verdicts reproduced**;
`variants.py` = my own correct/wrong programs; `robust.py` = hostile submissions).

## How a submission is run
* One child process per `verify` call (`sys.executable -I verifier.py --child …`, new session, empty env, cwd = temp dir,
  stdin/stdout/stderr = /dev/null, address-space cap 3 GiB). The code is `exec`'d as a whole module with
  `__name__ = "submission"` (so `if __name__ == "__main__":` blocks do not run). Nothing is added to the namespace:
  a missing `from typing import List` is a load error -> FAIL (reference does the same, P006 example).
  Module-level `print`s, `input()`, `sys.exit()`, syntax errors, a missing/non-callable entry point -> FAIL
  (prints are harmless, the others are load failures).
* The grader process generates inputs **and** expected outputs (oracles in `verifier.py`) and sends only the inputs
  (JSON) to the child. The child streams one JSON line per call back over a private pipe; the grader compares.
  Nothing from the submission is unpickled/exec'd in the grader. Exceptions, `os._exit`, child crash, unserialisable
  results -> FAIL.
* Fresh argument objects for every call. The first failing call ends the run (FAIL).
* Limits: **4.0 s per call** (same limit the reference reports), 8 s to import the submission, 26 s hard cap for the
  whole `verify`. Time-outs are enforced by the grader (SIGKILL of the child's process group), so a bare `except:` in
  the submission cannot swallow them. Cheap tests come first, "killer" tests (e.g. `fibfib(57)`) early so slow
  programs fail fast.
* Comparison is Python `==` on the decoded result (lists vs tuples are kept apart, so `['bcd', False]` != `('bcd', False)`).
  int-vs-float and bool-vs-int are *not* distinguished (`7.0 == 7`), because the reference accepted float elements in
  P123 results for small n. Numpy scalars/arrays are converted to Python values. Floats only for P002 (below).
* `verify` never raises (any internal error -> "FAIL"); unknown task id -> "FAIL".

## Evidence about the reference grader used (from `examples/`)
Tests are HumanEval(+)-like: the original HumanEval checks plus adversarial extras (huge ints, denormals, odd strings),
expected values come from a reference solution, per-call limit 4 s. Where the examples show a quirk I reproduce it;
where the reference's tests are unknown I only use inputs whose answer is dictated by the statement / by the examples,
and I leave genuinely ambiguous inputs out.

## Per task
**P000 has_close_elements** – oracle: exists pair with `abs(a-b) < threshold` (strict: `[1..5], 1.0 -> False`, reference
rejects `<=`). Non-adjacent pairs matter (unsorted list). Empty/1-element lists -> False; threshold 0 / negative -> False.
Includes 400-element lists (quadratic solutions fine).

**P002 truncate_number** – oracle `x % 1.0`; floats are compared with `abs(out-exp) <= 1e-6 + 1e-7*abs(exp)` (HumanEval's
own tolerance; a string-splitting solution passed `1.33` in the reference since its first failure was `1e-323`).
Inputs include denormals (`1e-323`, `5e-324`), 1e16..1e308, integers-valued floats. Output must be int/float, finite.

**P006 parse_nested_parens** – groups split on spaces, empty groups skipped (`'' -> []`, reference rejects `split(' ')`
without filtering), depth = max nesting. Only balanced groups; leading/trailing/multiple spaces included; deep (400) nesting.

**P009 rolling_max** – `[] -> []`, negatives (running max must not start at 0), big ints, lists up to 3000.

**P022 filter_integers** – `bool` is **not** an integer (reference expects `[True, False, None, 0, -10, …] -> [0, -10]`),
floats like `3.0`, strings of digits, nested containers, inf excluded; big ints kept.

**P023 strlen** – `len` in code points, incl. empty, unicode, emoji, NUL, 200 000-char strings.

**P032 find_zero** – the one non-obvious task. Observed in the examples: a very accurate bisection (200 iterations) and
a 1e-10 bisection are both FAIL on the ill-conditioned inputs `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]` /
`[9450000, 9, -7, 3, 2, 8, 2, -4, -10, 6, 5, -1]` (valid by the docstring: even length, non-zero leading coefficient),
while a program that is mathematically wrong but **empties the list it is given** (`xs.reverse(); xs.pop()` loop) is PASS.
That is explained by a residual check `|poly(xs, out)| <= ~1e-6` evaluated on the list object *after* the call
(an emptied list evaluates to 0) and with an evaluator more exact than `math.pow`-sums (the 200-iteration bisection has
residual exactly 0.0 under the submission's own `poly` but ≈4.9e-3 exactly; even the nearest double to the root has
|residual| ≥ 3.8e-3 there, derivative ≈ -2.5e12). I reproduce exactly that: exact `Fraction` evaluation of the polynomial
as passed in (after the call), tolerance 1e-6, `out` must be a finite int/float. Consequences (deliberate, to match the
reference): genuine floating-point solvers FAIL because the ill-conditioned inputs cannot be satisfied to 1e-6 by any
double, and input-mutating programs PASS. 19 polynomials: docstring ones, HumanEval-style random ones, the two above.
This is the task where "reference-faithful" and "mathematically correct" disagree most; I chose reference-faithful.

**P039 prime_fib** – n = 1…12 (expected 12th = 99194853094755497, the reference's own failing call), several repeated
calls in mixed order (state must not break). Oracle: Fibonacci numbers + deterministic Miller-Rabin. n ≥ 13 is not
tested (a trial-division oracle could not produce it; keeps probabilistic solutions safe). Trial-division solutions time
out at n = 12 (4 s) exactly as in the reference.

**P052 below_threshold** – strict `<` for all elements (`x == t` -> False), empty list -> True, negatives, floats, 100 000-long lists.

**P063 fibfib** – n = 0…150 (iterative or memoised recursion fine; naive recursion dies at 57 like the reference). Negative n not tested.

**P076 is_simple_power** – semantics `exists integer k >= 0: n**k == x` (examples: `(-2,-2) -> True`, `(82,1) -> False`
[naive loops hang], `(1,n) -> True` for every n incl. 0). Full grid n in [-6,7], x in [-40,40] plus large powers (3**50,
10**18, 2**40 ± 1, 5**20, 7**15) and float-log traps (243,3). **`(0,0)` is not judged** (ambiguous); `(0,n≠0) -> False`,
`(x∉{0,1}, 0) -> False`, `n = ±1` handled by the formula above. Oracle cross-checked against brute force and against the
PASS example.

**P099 closest_integer** – the reference's oracle is **float based**: `closest_integer('-578000000007654321.12345')` is
`-578000000007654272` (exact/Decimal/Fraction solutions are FAIL, the float solution is PASS). Oracle: `float(value)`,
then round half away from zero exactly. Inputs: halves of both signs (`'14.5'`, `'-0.5'`, `'2.5'` – banker's rounding
fails), trailing zeros, big values (including the example and a 1e30 string). Pathological float-parse ties
(`'0.49999999999999994'`, `'2.4999999999999999999'`) are deliberately not tested.

**P102 choose_num** – positive ints; `x > y -> -1`, `x == y` odd -> -1; ranges up to 1e6 (loop solutions allowed).

**P112 reverse_delete** – returns a **tuple** `(string, is_palindrome)`; every occurrence of any char of `c` removed
(deleting only one occurrence fails); empty strings, case sensitive.

**P123 get_odd_collatz** – ints of any size (reference uses a 34-digit n; float arithmetic breaks), list sorted ascending,
`n = 1 -> [1]`, no duplicates. Float elements equal to ints are accepted (`==`).

**P124 valid_date** – exact format `mm-dd-yyyy`: two digits `-` two digits `-` four ASCII digits (zero padded, `04-02-2-20`,
`01-04-2022-32-2000`, `1-1-2000`, spaces, other separators -> False), month 1..12, day 1..31/30/**29 for February in every
year** (no leap-year logic; `strptime` solutions fail on `02-29-2001`), year `0000` allowed. Whitespace-padded and
newline-terminated strings are not tested (ambiguous).

**P126 is_sorted** – non-decreasing and no value more than twice (`[1,2,2,3,3,4] -> True`, `[1,2,2,2,3,4] -> False`);
empty list -> True; non-negative ints only (negatives are excluded by the statement).

**P127 intersection** – length = `end - start` of the closed intersection (not the point count); disjoint -> "NO"; length 0/1 -> "NO";
primes up to 4.3e9 and ~1e12 (the reference's `[-1000000001, 20]` twice -> length 1000000021 is prime, so `range(2, n)`
primality loops time out). Intervals passed as lists (as the reference does), the first three docstring cases as tuples.

**P128 prod_signs** – `[] -> None`, any 0 -> 0, otherwise `±sum(abs)`; big ints.

**P135 can_arrange** – largest index `i >= 1` with `arr[i] < arr[i-1]`, else -1; `[] -> -1`; distinct values only
(statement guarantee), lists up to 1500 elements, negatives.

## Not decided by evidence (my choice)
Non-int/float/None inputs beyond what each statement mentions, whitespace variants for P124, `(0,0)` for P076,
n >= 13 for P039, ties in float parsing for P099, tab/newline separators for P006, unbalanced parentheses for P006
are all left untested so either behaviour passes.
