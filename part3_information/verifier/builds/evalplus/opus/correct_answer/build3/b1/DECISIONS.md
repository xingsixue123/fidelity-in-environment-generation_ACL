# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. There are no data files. All test inputs
are generated deterministically inside `verifier.py`, using `random.Random` with a fixed seed per task plus
hand-written cases. Expected outputs come from independent implementations in the same file (`_ref_*`).

## General harness decisions

* **Isolation.** Each `verify` call writes a small runner, the submission and the encoded test inputs to a
  fresh temp directory. It then runs `sys.executable -B _runner.py ...` in a new session with stdin, stdout and
  stderr pointed at `/dev/null`. The child gets a 4 GiB address-space limit, a 256 MiB file-size limit, no
  core dumps, and BLAS/OpenMP threads set to 1.
* **Time limit.** Each submission gets 10 s of wall-clock time for its whole test run, import included. On a
  timeout the whole process group is SIGKILLed and the verdict is FAIL. The group is also killed after a
  normal exit, so forked children cannot outlive the verdict. The references take about 0.02 to 0.07 s, so
  the limit only catches hangs and drastically slow algorithms. A single `verify` call takes at most about 15 s.
* **Loading.** The submission runs as a module named `solution` (`__name__ != "__main__"`), so
  `if __name__ == "__main__":` blocks (demos, `input()`, doctest runs) do not execute. Top-level code does
  run. If it raises, calls `sys.exit`, or the source does not compile, the verdict is FAIL.
* **Preamble.** Before the submission runs, the module namespace receives the names the task statement itself
  provides:
  * `List`, `Tuple` and `Any` from `typing`, for the tasks whose header imports them.
  * For P032, `math` and the statement's own `poly(xs, x)` helper.

  A submission that relies on these without re-declaring them still works. A submission's own definitions
  override them.
* **Calls.** The child decodes fresh argument objects for every call, so mutating arguments (as the P032
  reference does with `xs.reverse()`) cannot affect other tests or the expected values. Each return value is
  serialized right away into a tagged JSON form, and all comparisons happen in the grader process. The child
  is trusted only to report what the function returned. Any exception during a call (including `SystemExit`
  and `RecursionError`) counts as a failed test.
* **Verdict.** PASS only if the program loads, the function exists and is callable, and every test returns an
  acceptable value. Unknown task ids, non-string arguments, empty code, timeouts, crashes and missing results
  all give FAIL. `verify` catches all internal exceptions and returns FAIL.
* **Type strictness (default).** Results are compared with type-strict equality:
  * `bool` is not `int`, and `int` is not `float`.
  * `list` and `tuple` are not interchangeable.
  * `str` must be `str`, and `None` must be `None`.

  The return annotations and doctest examples fix these forms. For example, a doctest showing `10` does not
  match `10.0`. NumPy scalars are accepted as their Python equivalents (`np.int64` as `int`, `np.float64` as
  `float`, `np.bool_` as `bool`). NumPy arrays are not accepted where a list is required. The exceptions are
  listed per task below: P002 and P032 use numeric tolerance, and P128 uses `==` semantics.
* **Ambiguity policy.** Where the statement allows more than one reasonable reading, the tests avoid inputs
  where the readings disagree, rather than picking one reading. Such inputs are listed per task as
  "not tested". Inputs that the statement settles explicitly are tested, even when common solutions get them
  wrong.

## Reference answers that fail

The provided reference set (`ref_A`) passes 18 of 20 tasks. Two references do not implement the statement,
and the grader FAILs them on purpose:

* **P032**: the reference returns `xs[0] + ...` computed with `result = xs.pop() + result * result`, which is
  not a root finder. `find_zero([1, 2])` returns `3`, while the doctest expects `-0.5`. `find_zero([-6, 11, -6, 1])`
  returns `4853210`, while the doctest expects `1.0`.
* **P124**: the reference's month table is `[31, 29, 31, 29, ...]`, which gives April a maximum of 29 days.
  Rule 2 of the statement allows 30 days for months 4, 6, 9 and 11. `valid_date('04-30-1999')` must be True;
  the reference returns False. With that single entry corrected to 30, the reference passes.

## Per-task decisions

### P000 `has_close_elements(numbers, threshold)`
* Valid inputs: lists of floats, including empty and single-element lists, with a positive float threshold.
  "Closer than threshold" is read as strict: `|a - b| < threshold` for some pair of different indices.
* Tests:
  * The docstring and HumanEval examples.
  * Exact ties, where the minimum distance equals the threshold. These must give False.
  * 150 random lists of multiples of 1/16, with thresholds of the form (k + 1/2)/16. All arithmetic is exact
    and no difference can equal the threshold, so any formulation of the comparison gives the same answer.
* Not tested: threshold ≤ 0.
* Output: exact `bool`. Returning `1`/`0` fails.

### P002 `truncate_number(number)`
* Valid inputs: positive floats in [0.001, 10^6) with up to 6 decimals, including integer-valued floats such
  as `5.0`. The bounds keep `repr()` free of exponent notation, so string-based solutions are not penalized
  for that. 0, negatives and huge values are not tested.
* Expected: `number - floor(number)`. Accept an `int` or a finite `float` (not `bool`) within 1e-6 absolute.

### P006 `parse_nested_parens(paren_string)`
* Valid inputs: one or more non-empty balanced groups separated by single spaces, with no leading or trailing
  spaces. Each group is a single top-level `( ... )` unit, as in every example. Depths go up to 60.
* Not tested: multiple or leading spaces, the empty string, and groups like `()()`. On these the readings
  diverge (`split()` vs `split(' ')`, and what counts as a group).
* Output: exact `list` of `int`.

### P009 `rolling_max(numbers)`
* Valid inputs: lists of ints, including the empty list, negative numbers and lists of up to 1000 elements.
  An all-negative list catches solutions that start the maximum at 0.
* Output: exact `list` of `int`.

### P022 `filter_integers(values)`
* "Integers" means Python `int` values.
* Inputs mix the following:
  * ints, including negative and very large ones
  * non-integral floats, and integer-valued floats such as `3.0`, which are floats and must be dropped
  * strings, including digit strings like `"5"`, which must be dropped
  * `None`
  * lists, including nested lists containing ints, which must not be flattened
  * dicts, tuples and sets
* Not tested: `bool`. It is an `int` subclass and could reasonably be read either way.
* Output: exact `list`, keeping order and duplicates.

### P023 `strlen(string)`
* Valid inputs: any `str`, including empty strings, whitespace, non-ASCII characters and emoji, and a
  100000-character string. Length means the number of code points, i.e. `len`.
* Output: exact `int`.

### P032 `find_zero(xs)`
* Valid inputs: integer coefficient lists of even length (2 to 8) whose last (leading) coefficient is
  non-zero, so the polynomial has odd degree and at least one real root. Inner coefficients may be zero. The
  tests include:
  * the doctests
  * 100 HumanEval-style lists with all coefficients non-zero and in [-10, 10]
  * 40 random lists with some zero coefficients
  * hand-written cases: a root at 0, the triple root (x−1)³, x³ ± constant, and roots at 25, −60, 120 and 150.
    The root at 150 catches solutions with a fixed search bracket.
* Acceptance: any one root is acceptable. The return value must be an `int` or a finite `float`; `complex`,
  `None` and `bool` fail. With x the returned value, the polynomial is evaluated exactly (`Fraction`), and the
  value passes if either:
  * `|p(x)| ≤ 1e-4`, which is the HumanEval criterion, or
  * `p` changes sign or vanishes on `[x − δ, x + δ]` with `δ = 1e-6·max(1, |x|)`, i.e. x is within 1e-6
    (relative) of a true root.

  The second criterion avoids penalizing accurate roots of steep polynomials, where `|p|` cannot get below
  1e-4 in floating point. Low-precision answers (for example a bisection stopped at width 1e-2) fail.

### P039 `prime_fib(n)`
* Valid inputs: n = 1 to 11. The answers are 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437 and
  2971215073. Each n is tested once in order and once in a shuffled order, which catches broken caching.
* n ≥ 12 is not tested: the 12th value, F83 ≈ 9.9e16, is out of reach for plain trial division.
* Output: exact `int`.

### P052 `below_threshold(l, t)`
* Valid inputs: lists of ints or floats, including negatives, with an int `t`. "Below" is strict, so an
  element equal to `t` gives False, as in the HumanEval tests.
* The empty list is valid and must give True (vacuously, "all numbers are below t"). `max(l) < t` crashes on
  it and fails.
* Output: exact `bool`.

### P063 `fibfib(n)`
* Valid inputs: n = 0 to 40, plus 50, 64, 75, 100, 150, 200, 250, 300, and 15 random values ≤ 300.
* The statement asks for an *efficient* implementation, so exponential naive recursion fails by timeout
  (n ≥ about 30 cannot finish).
* n is capped at 300 so that memoized recursion (`lru_cache`, or a memo decorator written in Python that uses
  about 2 frames per level) stays under the default recursion limit.
* Output: exact `int`.

### P076 `is_simple_power(x, n)`
* Valid inputs: integers x ≥ 1 and n ≥ 1. "Simple power" means `n**k == x` for some integer k ≥ 0, so:
  * x = 1 gives True for every n.
  * n = 1 gives True only for x = 1, matching the examples `(1, 4)`, `(1, 1)` and `(3, 1)`.
* Tests:
  * the full grid x = 1..300 × n = 1..12
  * powers and near-powers up to about 2^63: `125, 5`, `243, 3`, `3**25`, `2**62`, `2**50 ± 1`, `3**30 ± 1`, …
  * 60 random n^k + {0, ±1, n, 2}

  These catch float-logarithm solutions (`int(log)`, `log(...).is_integer()`, loose tolerances), which are
  wrong on these valid inputs.
* Not tested: x ≤ 0, n ≤ 0 (meaning of `n**int` is unclear, and many loops would hang).
* Output: exact `bool`.

### P099 `closest_integer(value)`
* Valid inputs: plain decimal strings (optional `-`, digits, optional `.` followed by 1 to 4 decimals),
  |value| ≤ 100000.5, with trailing zeros such as `"14.50"`. At this size `float()` represents every `.5`
  exactly and keeps every other value clearly away from `.5`, so float-based solutions are not penalized for
  representation error.
* Not tested: `+` signs, whitespace, exponents, a leading or trailing `.`, and `"-0"`.
* Expected: round half away from zero (`Decimal` with `ROUND_HALF_UP`).
* Output: exact `int`. The doctests show `10` and `15`, so a returned `15.0` fails.

### P102 `choose_num(x, y)`
* Valid inputs: positive ints. The reference loops over `range(x, y+1)`, which also establishes that ints are
  the intended type. x > y must give −1.
* Tests:
  * x == y, both odd and even
  * 150 random pairs ≤ 2000
  * a few large values with narrow ranges, around 10^9 and 10^12
  * ranges no wider than 10^5, so O(y−x) scans are fine
* Not tested: float arguments.
* Output: exact `int`.

### P112 `reverse_delete(s, c)`
* Valid inputs: lowercase ASCII strings. `c` may be empty (nothing is deleted) and `s` may be empty
  (`('', True)`).
* Not tested: mixed case, spaces and punctuation, which would make "palindrome" ambiguous.
* Output: exact `tuple` of (`str`, `bool`). A list fails.

### P123 `get_odd_collatz(n)`
* Valid inputs: n = 1..100, about 60 random n ≤ 10^6, and some hand-picked values such as 837799 and 2^40.
  Only values whose Collatz sequence has at most 600 steps are used, so recursive solutions stay within the
  recursion limit.
* Output: exact `list` of `int`, sorted ascending. A list built with `/` division contains floats and fails.

### P124 `valid_date(date)`
* The rules are applied as written:
  * The month must be 1–12.
  * The day must be 1–31 for months 1, 3, 5, 7, 8, 10 and 12, and 1–30 for months 4, 6, 9 and 11.
  * The day must be 1–29 for month 2 in **every** year, so `'02-29-2001'` is True. Leap-year or `datetime`
    based solutions fail.
  * The year has no constraint beyond the format.
* Tests:
  * every month crossed with days 28–32
  * about 400 random well-formed `mm-dd-yyyy` strings, with month 00–99 and day 00–99
  * the docstring and HumanEval examples
  * clearly malformed strings: `''`, `/` or `.` separators, missing or extra parts, letters, doubled `-`,
    and extra characters after the year
* Format strictness is ambiguous. `mm-dd-yyyy` taken strictly rejects `'4-5-2000'`, while the original
  `strip()`/`split('-')`/`int()` style accepts it. Every test input is therefore checked under both a strict
  and a lenient parser, and only inputs on which they agree are kept. Untested as a result: single-digit
  fields, years that are not 4 digits, signs, and surrounding whitespace.
* Output: exact `bool`.

### P126 `is_sorted(lst)`
* Valid inputs: lists of non-negative ints, including `[]` and lists of up to about 2400 elements.
* Expected: True iff the list is non-decreasing and no value occurs more than twice. A list that is unsorted
  or contains a triple gives False.
* Output: exact `bool`.

### P127 `intersection(interval1, interval2)`
* Valid inputs: tuples `(start, end)` of ints with start ≤ end, including negative and degenerate intervals.
  Most coordinates are within ±1000, with a few up to ±10^5.
* "Length" is `end − start` of the intersection, as fixed by the example where (2, 3) has length 1. Length ≤ 1
  or no overlap gives "NO".
* Output: exact `str`, `"YES"` or `"NO"`.

### P128 `prod_signs(arr)`
* Valid inputs: lists of ints, including zeros and negatives, values up to ±10^9, and `[]`. The empty list
  must give `None`.
* Output: `None` for the empty list. Otherwise an `int`, or a `float` that is `==` to the expected value. The
  docstring states its examples as `== -9`, and all test values are exactly representable as floats. `bool`
  fails.

### P135 `can_arrange(arr)`
* Valid inputs: lists of distinct ints (negatives allowed), including `[]` and lists of up to 1000 elements.
* Expected: the largest i with `arr[i] < arr[i-1]`, or −1 if there is none.
* Output: exact `int`.

## How the grader was tested

`selftest/run_selftest.py` runs `selftest/cases.py`: 114 programs written for this purpose.
* For every task there are alternative correct solutions, which must PASS, and plausible wrong ones, which
  must FAIL. The wrong ones include off-by-one errors, `<=` vs `<`, banker's rounding, `int(log)`, leap-year
  logic, a fixed root bracket, exponential recursion, and wrong return types.
* There are also harness-abuse programs:
  * Expected to FAIL: infinite loops at import and at call time, syntax errors, missing or non-callable
    functions, `sys.exit` and `os._exit`, SIGKILL to itself, a memory bomb, `input()` at import, and
    infinite recursion.
  * Expected to PASS: heavy printing, lingering threads and forked children, files written to the cwd, and
    argument mutation.

All 114 match their expected verdict. All 20 references give PASS except P032 and P124, for the reasons
above. Run it with `python3 selftest/run_selftest.py [ref_dir]`.
