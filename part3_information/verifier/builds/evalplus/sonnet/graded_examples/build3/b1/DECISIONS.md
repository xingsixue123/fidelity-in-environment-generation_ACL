# Grader decisions

`verifier.py` is a single file with no data files. The reference implementations and test generators live in it
and are deterministic (fixed seeds). Each `verify` call:

1. builds the test list for the task (arguments plus expected value from a reference implementation),
2. writes it, the runner script and the submission into a fresh temp dir,
3. runs `sys.executable runner.py` there (new session, stdin = /dev/null, stdout/stderr discarded, address-space,
   file-size and core limits, single-threaded BLAS),
4. returns PASS only if the runner wrote `PASS <random token>` as its only result line. Anything else is FAIL:
   non-zero exit, crash, `os._exit`, no result, or wall clock above 24 s.

## General rules (taken from the 60 graded examples)

* The submission is exec'd exactly as submitted, as module `submission` (so `__name__ != "__main__"` and
  main-guard code does not run). Nothing from the task header is injected. A missing `from typing import List`
  gives a `NameError` at load, which is FAIL; a stray line like `python` is also FAIL (both seen in the examples).
  If a submission calls a helper such as `poly` without defining it, that is FAIL too.
* Top-level prints are swallowed. An exception or `sys.exit` at import is FAIL. A missing or non-callable
  function is FAIL.
* The tests run in order and stop at the first failure. Each call has a 4.0 s limit (the reference used
  4.0 s per call). SIGALRM enforces it, and a watchdog thread kills the runner if a submission swallows the
  alarm. A call that finishes after the limit is also FAIL.
* Output comparison is Python `==` semantics, as the reference seems to use:
  * `5.0 == 5` and `True == 1` are accepted. P123's float-returning submission passed small cases and failed only
    on the huge input.
  * Container types are strict: list is not tuple, so P112 must return a tuple.
  * `None` must be `None`.
  * numpy scalars are unwrapped, but arrays and other objects are FAIL.
  * Float expected values (only P002) use `abs(diff) <= 1e-6 + 1e-7*|exp|`, like `np.allclose`.
    The reference shows tolerance: P002's string-based submission fails on `1e-323` (IndexError), not on `1.33`.
* Inputs are fresh objects for each call. Argument lists are passed as plain lists, as in the reference
  (e.g. P127 intervals are lists).
* Only inputs allowed by the statement are used (positive numbers, distinct values, and so on).
  Where the statement is ambiguous, I either test only inputs on which every sensible reading agrees,
  or follow the reference's visible behaviour (listed below).

## Per task

* **P000** has_close_elements: strict `<`, any pair (not only adjacent). Test distances are exact or kept 10%
  away from the threshold. Includes the empty list, a single element, threshold 0 and negative thresholds,
  and lists up to 1500 elements (O(n²) is fine).
* **P002** truncate_number: expected is `x % 1.0`. Includes denormals (`1e-323`, `5e-324`), huge floats (1e100,
  where the answer is 0.0) and numbers like 1.33 and 123.456. Float tolerance as above.
* **P006** parse_nested_parens: split on spaces and ignore empty tokens, so `''` gives `[]`, and leading,
  trailing and repeated spaces are covered. Inputs are balanced groups only.
* **P009** rolling_max: negatives (so an initial 0 is wrong), the empty list, and a 2000-element list.
* **P022** filter_integers: `bool` is not an integer (the reference rejects `isinstance(x, int)`).
  Includes floats such as 1.0, strings, nested containers, bytes, complex and huge ints.
* **P023** strlen: ordinary and non-ASCII strings, long strings, `''`.
* **P032** find_zero: the oracle replicates the reference's behaviour as far as the examples reveal it.
  * It checks `|poly(xs, out)| <= 1e-6`. The residual is computed exactly (Fractions) on the list object that
    was passed to the submission, after the call. Two examples force this:
    * the PASS example is a nonsense function that consumes `xs` with `pop()`. It passes only because
      the check runs on the emptied list, so the same-object check is kept;
    * two legitimate bisection solutions fail on `[9450000, 9, -7, 3, 2, 6, 1, -4, -10, 6, 17, -1]`. One of them
      returns exactly the expected value, so the reference's residual check is stricter than float noise at
      such magnitudes.
  * Tests are two fixed lists, 12 HumanEval-style random small lists, and the two large-coefficient lists from
    the examples. As a consequence essentially no honest floating-point solution passes (the exact residual at
    the best float root of the last list is about 5e-3); only list-consuming submissions do. I kept this
    deliberately, because it is what the reference verdicts show.
  * The tolerance (1e-6) barely matters given the above. The examples only constrain it to the range
    [1.2e-7, 1.3e-3].
* **P039** prime_fib: n = 1..12 (the 12th is 99194853094755497). Trial division up to sqrt for the 12th term
  needs more than the 4 s limit, as in the reference (a trial-division submission is rejected for timing on 12).
  Miller-Rabin or table lookups are accepted.
* **P052** below_threshold: strict `<`, the empty list is True, negatives, boundary values `t == max`,
  and a 100k-element list.
* **P063** fibfib: n = 0..150, including 57 (naive recursion times out there in the reference).
  Negative n is not tested.
* **P076** is_simple_power: true iff `n**k == x` for some integer k >= 0 (so `(1, anything)` is True).
  `(-2, -2)` is True (shown in the reference), as are `(4, -2)`, `(-8, -2)`, `(1, 0)`, `(0, 0)` and `(-1, -1)`.
  `(82, 1)` and `(3, 1)` are False. The test list includes the `n == 1` hang cases, plus n = 0, -1 and negative
  bases, and big values such as 10**18 and 2**100. This matches the accepted example on every input.
* **P099** closest_integer: the expected value comes from `float(value)`, ties away from zero. This is
  deliberate: the reference expects `-578000000007654272` for `'-578000000007654321.12345'` and rejects an
  exact Fraction solution. Tests include ties (`'14.5'`, `'-14.5'`, `'-6.5'`, `'0.5'`, `'14.50'`), values just
  off the tie, and two beyond-2**53 values. Strings whose float conversion lands on a tie without ending in
  `.5` are avoided (the canonical and the simple float solution disagree there).
* **P102** choose_num: positive ints only. `x > y` gives -1, `x == y` odd gives -1. Ranges are at most 1e5 wide
  (a linear scan must pass, as the accepted example does). There are huge values with tiny ranges.
* **P112** reverse_delete: a tuple `(string, bool)`. Includes an empty `s` and an empty `c`, and repeated
  characters in `c`. The deletion is per character, not per occurrence.
* **P123** get_odd_collatz: n >= 1, includes n = 1 (`[1]`), 14, 5, and a 34-digit number (floats fail there,
  as in the reference). The output is a sorted list of ints (`5.0 == 5` is accepted).
* **P124** valid_date: valid iff the string matches `dd-dd-dddd` (ASCII digits), 1 <= month <= 12 and
  1 <= day <= month limit, with February limited to 29 regardless of year (the statement says so). The year is
  any four digits. The accepted example is a regex-strict solution; the reference's other tests
  (`'04-02-2-20'`, `'01-04-2022-32-2000'`) are included.
  * Deliberately not tested, because the statement and the reference are ambiguous: unpadded forms like
    `'3-11-2000'`, 3-digit years, surrounding whitespace, and 29 February in non-leap years (a
    `strptime`-based solution disagrees with the statement there).
  * Inputs where all readings agree are tested, including wrong separators, extra parts, non-digits, month 0 or
    13, day 0 or 32, and day 31 in 30-day months.
  * Years such as 1800, 3000 and 9999 are tested as valid, so a year-range restriction fails.
* **P126** is_sorted: non-decreasing, and any value occurring more than twice gives False. The empty list is True.
  Non-negative ints only, as the statement says. Includes `[1,2,2,3,3,4]` True and `[1,2,2,2,3,4]` False.
* **P127** intersection: length = end - start (not +1), YES iff the length is prime, and no overlap or
  length 0/1 gives NO. Intervals are lists, as in the reference. Includes the reference's
  `[-1000000001, 20]` pair (length 1000000021, prime), 10**9+7 and 10**12+39, so a linear primality loop fails
  on time.
* **P128** prod_signs: `None` for `[]`, 0 if any zero, otherwise sign times sum of magnitudes. Includes a
  50000-element list and big values.
* **P135** can_arrange: the largest i with `arr[i] < arr[i-1]`, otherwise -1. The empty list gives -1.
  Values are always distinct (the statement guarantees it), and negatives are included.

## Validation done

* All 60 example submissions get the reference verdict. The first failing input in my tests agrees with the
  reference's reported input wherever the example shows one (the order of tests differs in a few cases, which
  only changes which input is found first).
* The reference implementations were cross-checked against independent ones (brute force for P076, naive
  Collatz for P123, canonical for P099, a primality loop for P127).
* 25 additional hand-written correct solutions pass (including a `strptime` and a `strip()`-lenient valid_date), and
  145 wrong, hanging, crashing, `sys.exit`ing, syntax-error, missing-function and print-only programs fail. A separate
  set of hostile programs (swallow-the-alarm, memory bomb, stdin read, `os._exit`, fork) gets the expected verdicts.
  The worst-case time for a failing submission is about 6 s, and passing solutions take under a second.
