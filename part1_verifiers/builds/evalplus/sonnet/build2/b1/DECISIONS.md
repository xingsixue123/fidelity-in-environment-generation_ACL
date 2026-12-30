# Grader decisions (batch_1)

Deliverable: `verifier.py` -> `verify(task_id, code) -> "PASS" | "FAIL"` (single file, no data files needed).
`tests/selftest.py` is my own regression suite (good and deliberately wrong programs for every task).

## How it works (all tasks)

* Each call runs the submission in its own subprocess: `sys.executable -I runner.py`, in a fresh temp dir, new
  session, stdin/stdout/stderr = /dev/null, wall-clock timeout **10 s** per task (so one `verify` call is <= ~12 s),
  address-space limit 8 GiB, CPU limit, file-size limit. The whole process group is killed afterwards.
* The submission is loaded as a module named `submission` (so `if __name__ == "__main__":` blocks do **not** run;
  `input()` fails with EOF). The function is called on pre-generated argument tuples (fresh copy per call).
  Return values are encoded with type tags (bool/int/float/str/list/tuple/dict/None) and written to a result file;
  expected values come from trusted reference implementations in `verifier.py` and are compared in the parent.
* FAIL on: syntax error / exception at import, missing or non-callable function, any exception on any case, wrong
  value, wrong **type**, timeout, crash, `sys.exit`, memory blow-up, unknown task id, empty code. `verify` never raises.
* **Type strictness**: results are compared by value *and* type. Declared/shown `int` results must be `int` (not
  `float`, not `bool`), `bool` results must be real `bool`s (not 0/1), `List` results must be `list` (not tuple /
  generator / ndarray), P112 must be a `tuple`, P127 must be the strings "YES"/"NO". numpy scalars are accepted as
  their Python counterparts. (P002/P032 accept int or float numbers.)
* **Statement header is pre-loaded**: the imports / helper code shown in the task file before the target function
  (`from typing import List, Tuple, Any`, and for P032 `import math` + `poly`) are executed in the module first, then
  the submission. So a submission that omits `from typing import List` or relies on the given `poly` still works; a
  submission that defines its own versions overrides them.
* Inputs are fresh per call, so a submission that mutates its argument cannot affect later cases. Test cases are
  deterministic (seeded) and include the docstring examples, the usual edge cases and 100-600 random cases per task.
* Float tolerance only where floats are inherent (P002, P032); everything else is exact.

## Per task

| Task | Valid inputs tested | Notes / ambiguous things I decided |
|---|---|---|
| P000 has_close_elements | lists of floats (len 0..40, duplicates, negatives, unsorted), threshold >= 0 plus a few <= 0 | "closer than" is **strict** (`abs(a-b) < threshold`); diff == threshold -> False (checked with exactly representable values only, no 0.1+0.2 style borderline floats). Empty/1-element list -> False; duplicate values count as two numbers at distance 0. Close pairs that are not adjacent in input order are tested. |
| P002 truncate_number | positive **non-integer** floats (0.00001 .. ~1e6) | Result compared with abs tol 1e-9 (int or float accepted). Integer-valued inputs are excluded: "largest integer smaller than" vs "decimals always smaller than 1" is contradictory for them. Tiny values like 1e-5 are included (breaks str-splitting solutions that choke on `1e-05`). |
| P006 parse_nested_parens | non-empty strings of balanced groups separated by single spaces | No empty string / multiple spaces / unbalanced groups (unspecified). |
| P009 rolling_max | int lists incl. empty, negatives, big ints | empty -> `[]`; must return a `list`. |
| P022 filter_integers | mixed lists of ints, non-integral floats, str, None, list, dict, tuple, set, complex, bytes | Python `bool` and integer-valued floats (3.0) are **not** used as inputs (is `True` an integer? is `3.0`?) - ambiguous. Order and duplicates preserved, nested lists not flattened. |
| P023 strlen | strings incl. empty, unicode, NUL, newline, long (10k chars) | `len()` semantics (code points). |
| P032 find_zero | even-length coefficient lists with **non-zero last (highest-degree) coefficient**: ints in [-10,10], with inner zeros, 2-decimal floats, ints up to +-1000, some roots as large as ~5000 | Checked by **residual**, not by comparing roots: exact rational evaluation of the polynomial at the returned float must satisfy `abs(p(x)) < 1e-4` or `<= 1e-12 * sum(abs(c_i x^i))`. Any root is accepted; x must be a finite int/float. No inputs with a multiple non-zero root (numerically ill-posed). Submissions need not redefine `poly` (header preloaded). Fixed small search brackets (e.g. [-100,100]) fail on large-root inputs, by design. |
| P039 prime_fib | n = 1..11 (11th = 2971215073) | Larger n needs probabilistic primality / is not specified; plain trial division is fast enough up to n=11. A hard-coded list of only the first few values fails. |
| P052 below_threshold | lists of ints (and a few floats), t int | **Strict** `<`: an element equal to t -> False. Empty list -> True. Must return a real `bool`. |
| P063 fibfib | n = 0..40, 45, 50, 60, 75, 100, 150 | Statement asks for an *efficient* computation, so the naive exponential recursion is rejected (n >= 35 does not finish in 10 s; O(n)/memoised versions take microseconds). Max n=150 keeps memoised recursion under the default recursion limit. Negative n not tested. |
| P076 is_simple_power | x >= 1, n >= 1 (ints, also huge: 2**100, 3**39+1, 10**18 ...) | `x == n**k` for some integer k >= 0: x=1 -> True for every n (incl. n=1); n=1 and x != 1 -> False (docstring). x <= 0 and n <= 0 are not tested. Exact integer arithmetic is required (float `log`/`**(1/n)` solutions fail on e.g. 243=3**5, 3**39). Must return a real `bool`. |
| P099 closest_integer | strings of decimals ("10", "-14.5", "2.50000", "99999999.5", ...) with <= 8 integer digits and <= 4 fractional digits | Ties away from zero (Python's banker's `round` fails). Reference uses `Decimal` ROUND_HALF_UP. Must return `int` (not float). No exponent notation, no whitespace, no >15-digit inputs (float parsing would be inexact). |
| P102 choose_num | positive ints (also x > y, x == y, up to ~1e18) | Floats not tested ("even integer" is unclear for them). |
| P112 reverse_delete | arbitrary strings (letters of both cases, digits, space, comma), c may be empty or contain absent / repeated chars; s may be empty | Case-sensitive. Empty result string counts as a palindrome (`('', True)`). Must return a `tuple` `(str, bool)`. |
| P123 get_odd_collatz | n = 1..200 and some large (27, 871, 837799, 10**9+7, 2**40, ...) | Sorted ascending list incl. 1 (n=1 -> `[1]`); max chain length tested is 524 so recursive solutions fit in the recursion limit. |
| P124 valid_date | well-formed `dd-dd-dddd` strings for every month 0..13 x day 0..33,99 (year 2001) + random digit triples + many malformed strings (wrong separators, missing/extra parts, letters, empty string, wrong order) | Rule 2 is taken literally: **Feb 29 is valid in every year** ('02-29-2001' -> True; no leap-year logic), month 2 day 30 -> False, 30-day months reject 31. Ambiguous inputs are *not* tested: single-digit fields ('3-11-2000', '04-0-2040' is fine since day 0 is invalid either way), years that are not 4 digits, year 0000, leading/trailing whitespace, signs, underscores. Must return a real `bool`. |
| P126 is_sorted | non-negative int lists, incl. `[]`, singletons, adjacent duplicates, 3+ equal values, almost-sorted lists | A value occurring **more than twice** -> False; exactly twice is allowed (docstring examples); otherwise non-decreasing order. Empty list -> True (vacuously sorted). Must return a real `bool`. |
| P127 intersection | tuples of ints (negative, large), start <= end | Length = `end - start` of the intersection (not the number of integers); length 0/1 and "no overlap" -> "NO"; prime length >= 2 -> "YES". Lengths up to ~2e6 so that a plain O(n) primality loop is still fast enough. |
| P128 prod_signs | int lists incl. empty, zeros, negatives, big ints | empty -> `None`; any 0 -> `0`; result must be `int` (float -9.0 is wrong). |
| P135 can_arrange | lists of distinct numbers (mostly ints), incl. `[]`, singletons, sorted, reversed, negatives | Largest index i >= 1 with `arr[i] < arr[i-1]`, else -1; index 0 never counts; `[]` -> -1. Lists with duplicates are not tested (statement guarantees none). |

## Things deliberately NOT done

* No attempt to detect hard-coded lookup tables beyond testing a broad input set.
* No checking of side effects/printing (output is discarded) or of argument mutation.
* Python 3.12-specific behaviour is not relied on; I could only run the grader under 3.10 here (numpy was not
  installed in this sandbox, so the numpy-scalar acceptance path is only unit-checked with a stand-in class).
