# Grader decisions

## Execution model

- `verify(task_id, code)` only accepts the task ids listed in `verifier.py`.
  Unknown ids, non-string arguments, oversized submissions, syntax errors,
  missing functions, load-time exceptions, per-call exceptions, and timeouts
  all return `FAIL`.
- Submitted code is written to a temporary directory and executed by a fresh
  `sys.executable -I` subprocess. It is never executed in the grader process.
- The whole submission gets 8 seconds. The subprocess is started in a new
  process group; the group is killed on timeout or after the run.
- Submission stdout and stderr are discarded. Results are returned through a
  JSON file, so printing or raising does not corrupt the grader protocol.
- Return values are compared structurally. Lists are not interchangeable with
  tuples, integers are not interchangeable with booleans, and `None` is
  distinct from every other value. Numpy scalars/arrays are normalized to
  their Python equivalents when numpy is available.
- Each task has fixed edge cases plus deterministic pseudo-random cases with
  fixed seeds. All randomness is local to the verifier and reproducible.

## Per-task inputs and comparisons

- **P000 `has_close_elements`**: finite numeric lists and thresholds. The
  predicate is strict `abs(a-b) < threshold`. Empty/singleton lists are valid
  and return `False`; non-positive thresholds are also tested.
- **P002 `truncate_number`**: positive finite floats. Expected value is
  `number - int(number)`. Numeric output is accepted with absolute/relative
  tolerance `1e-9`.
- **P006 `parse_nested_parens`**: balanced groups of parentheses separated by
  whitespace. Empty input is valid and returns `[]`. Each group's value is its
  maximum nesting depth.
- **P009 `rolling_max`**: integer lists, including empty and negative values.
  Empty input returns `[]`.
- **P022 `filter_integers`**: arbitrary JSON-like values. Only values whose
  exact Python type is `int` are kept; `bool` is deliberately excluded, as in
  the task's meaning of "integers".
- **P023 `strlen`**: any string, including empty, whitespace, control
  characters, and non-ASCII Unicode. The result is Python's character count.
- **P032 `find_zero`**: even-length coefficient lists with nonzero leading
  coefficient. Any real zero of the stated polynomial is accepted, with
  tolerance `1e-6`; no particular ordering among multiple roots is required.
  A complex result is accepted only when its imaginary part is negligible
  (`<= 1e-8`), which allows real roots returned by numeric libraries as
  complex scalars. Tests cover linear, repeated-root, and higher odd-degree
  polynomials.
- **P039 `prime_fib`**: positive `n`. Tests cover `n = 1..10`; the expected
  values are the first ten prime Fibonacci numbers. Output must be an exact
  integer.
- **P052 `below_threshold`**: integer lists and integer thresholds. Every
  element must satisfy strict `< t`. The empty list returns `True`.
- **P063 `fibfib`**: nonnegative `n`, including the stated base cases and
  values through `n = 50`. Output must be an exact integer.
- **P076 `is_simple_power`**: positive integer `x` and `n`. `x == 1` is a
  power of every positive `n` (including `n == 1`); for `n == 1` and `x > 1`
  the result is `False`.
- **P099 `closest_integer`**: strings representing finite decimal numbers.
  The nearest integer is returned; exact halves round away from zero. Decimal
  arithmetic is used to define the expected tie behavior.
- **P102 `choose_num`**: positive integer endpoints, including `x > y`. The
  result is the largest even integer in the inclusive interval, or `-1`.
- **P112 `reverse_delete`**: arbitrary strings. Characters present in `c` are
  removed from `s`; the result is a `(string, palindrome_bool)` tuple.
- **P123 `get_odd_collatz`**: positive integers. The Collatz sequence includes
  its starting value and ends at 1. Unique odd values are returned in
  increasing order.
- **P124 `valid_date`**: exactly `mm-dd-yyyy`, with two digit month/day and a
  four digit year. Months are 1..12. Day limits follow the statement exactly:
  31 for months 1,3,5,7,8,10,12; 30 for 4,6,9,11; 29 for month 2. No leap-year
  rule or year range is added because the statement does not define one.
- **P126 `is_sorted`**: nonnegative integer lists. The list must be
  nondecreasing, and no value may occur more than twice in total.
- **P127 `intersection`**: integer intervals with `start <= end`. As in the
  statement's examples, intersection length is `end - start` (not the number
  of included integer points). The answer is `"YES"` only for a positive prime
  length; touching or disjoint intervals give `"NO"`.
- **P128 `prod_signs`**: integer lists. The result is the sum of absolute
  values multiplied by the product of signs, with any zero making the result
  zero. Empty input returns `None`.
- **P135 `can_arrange`**: integer lists without duplicates. The result is the
  largest index `i` for which `arr[i] < arr[i-1]`, or `-1` if none exists.

## Note on the supplied reference answers

The written task statements take precedence. Two supplied reference files do
not implement their statements as written:

- `ref_A/P032.py` does not return a zero of the stated polynomial. For example,
  with `xs = [1, 2]` it returns `3`, while `poly([1, 2], 3) == 7`.
- `ref_A/P124.py` uses 29 days for April, but the statement requires April to
  allow days 1 through 30.

Consequently those two reference files fail this grader, while implementations
that follow the task statements pass.
