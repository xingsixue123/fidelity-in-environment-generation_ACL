# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  The file
contains the test inputs, the reference values and a small subprocess runner.

## Execution policy (all tasks)

- Every call to `verify` starts a fresh child process with
  `sys.executable -I -c <runner>`, in a temporary working directory.  The
  submitted source is `exec`'d only in that child, never in the grader process.
- The child receives its payload on stdin and writes its JSON report to a
  private duplicate of stdout.  The submission's stdout and stderr are
  redirected to `/dev/null`, so printing cannot corrupt the report.
- Limits: 10 s CPU (`RLIMIT_CPU`), 12 s wall-clock timeout, 2.5 s per function
  call (SIGALRM), 64 MiB file-size limit, core dumps disabled.  A timeout, a
  crash, a non-zero child exit, malformed output or a missing report is `FAIL`.
  On wall-clock timeout the whole process group is killed.
- The submitted module is executed with `__name__ == "__submission__"`, so a
  conventional `if __name__ == "__main__":` block does not run.  Imports,
  helper functions and other top-level code are allowed.
- Test cases are deterministic (fixed RNG seed) and are rebuilt identically in
  every grader process.  Each task has between 9 and 47 cases: hand-picked
  edge cases plus pseudo-random cases.
- The grader never raises.  An unknown `task_id` or a non-string `code` is
  `FAIL`.
- Results are compared with strict built-in Python types: a boolean answer must
  be `bool` (not `0`/`1`), an integer answer must be `int` (not `bool`), a list
  answer must be `list`, a tuple answer must be `tuple`, etc.  NumPy scalars
  and arrays are normalised in the child (scalars to `bool`/`int`/`float`,
  arrays via `tolist()`), so a NumPy-using correct solution is not penalised
  merely for its container type.
- NaN and infinity are never accepted as numeric answers.

## Per-task decisions

### P000 `has_close_elements(numbers, threshold)`
"Closer than the threshold" is strict: a pair with `abs(a-b) == threshold`
does **not** count.  Inputs are lists of finite floats (including empty and
singleton lists, duplicates and negative values) and non-negative thresholds,
including `0.0`.  The extra `[1.0, 1.0], 0.0` case catches a `<=` mistake.
Output must be exactly `bool`.

### P002 `truncate_number(number)`
The result is `number - int(number)` for a positive finite float.  Values with
zero fractional part, one/two/three decimal places and zero integer part are
tested.  Result may be `int` or `float`, but must be finite; floats are compared
with `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`.

### P006 `parse_nested_parens(paren_string)`
Groups are balanced, non-empty parenthesis strings separated by single spaces.
Return the maximum nesting depth of each group as a `list[int]`.  `()`, nested,
sibling and mixed groups are tested, so returning one global maximum or a
constant is rejected.

### P009 `rolling_max(numbers)`
Standard prefix maximum.  Inputs are integer lists (empty, singleton, strictly
increasing, strictly decreasing, duplicates, negative values).  Empty input
returns `[]`.  Output must be `list[int]`.

### P022 `filter_integers(values)`
"Integer" means a value whose type is exactly `int`: floats (including `2.0`),
strings, `None`, dicts, lists, tuples and sets are excluded.  The Python
ambiguity of `bool` (a subclass of `int`) is deliberately avoided: no boolean
value is used as an input.  Output must be `list[int]`.

### P023 `strlen(string)`
Returns `len(string)` (Unicode code points, so an astral emoji has length 1).
Empty, ASCII, spaces, newlines, accented characters and emoji are tested.
Output must be exactly `int`.

### P032 `find_zero(xs)`
`xs` follows the statement: an even number of coefficients with the last
coefficient non-zero (odd degree, real root guaranteed).  Any real root is
accepted; there is no fixed expected root.  Each test polynomial has a
hand-verified list of all its real roots.  A result `x` passes iff it is a
finite real number, `|x| <= 1e6`, and within `5e-3` of one of those roots
(so a value rounded to the two decimals used by the examples is acceptable).
A defensive residual fallback also accepts a numerically exact real root that
is not in the hand-verified list.  Test polynomials have roots among
`-2, -1.5, -1, -0.5, -0.414..., 0, 1, 2, 2.414..., 3`; some roots lie outside
`[-1, 1]`, so a solver that only searches `[-1, 1]` fails.  A constant answer
such as `0.0`, or an answer `1e-2` away from a root, fails.

### P039 `prime_fib(n)`
`n = 1..9`; expected values are `2, 3, 5, 13, 89, 233, 1597, 28657, 514229`.
Both Fibonacci generation and primality checking must be correct; returning a
non-prime Fibonacci number, the n-th Fibonacci number, or a list capped at the
first five examples fails.  Output must be exactly `int`.

### P052 `below_threshold(l, t)`
Strictly below: `all(x < t)`.  Lists containing a value equal to `t` must
return `False`; an empty list returns `True`.  Integer lists and negative
values are tested.  Output must be exactly `bool`.

### P063 `fibfib(n)`
`fibfib(0)=0`, `fibfib(1)=0`, `fibfib(2)=1`,
`fibfib(n)=fibfib(n-1)+fibfib(n-2)+fibfib(n-3)`.  Tested for `n` from 0 to 100
(including the doctest values 1, 5, 8).  The statement explicitly asks for an
efficient computation, so an exponential naive recursion may hit the 2.5 s
per-call limit and fail.  Output must be exactly `int`.

### P076 `is_simple_power(x, n)`
Positive integer inputs.  `True` iff `x == n**k` for some integer `k >= 0`; in
particular `1` is a power of every `n`, and `n == 1` only gives `True` for
`x == 1`.  Exact powers (including 243=3^5, 125=5^3, 216=6^3, 1000=10^3,
15625=5^6) are included, so a `math.log`-based equality test is rejected.
Output must be exactly `bool`.

### P099 `closest_integer(value)`
`value` is a decimal string (optional sign, digits, optional fractional part;
no scientific notation is used).  Round to the nearest integer, with exact ties
going away from zero: `"14.5" -> 15`, `"-14.5" -> -15`, `"0.5" -> 1`,
`"-0.5" -> -1`, `"1.50" -> 2`.  Python's banker's `round()` therefore fails.
Output must be exactly `int`.

### P102 `choose_num(x, y)`
Positive integer endpoints.  Return the largest even integer in the closed
range `[x, y]`, or `-1` if there is none (including `x > y` and an odd
singleton range such as `[3, 3]`).  Output must be exactly `int`.

### P112 `reverse_delete(s, c)`
Remove every character of `s` that occurs in `c` (set semantics), then test
whether the remainder is a palindrome.  The empty string is a palindrome.
Return a **tuple** `(result, is_palindrome)`; a list with the same contents is
wrong.  Output must be `tuple[str, bool]`.

### P123 `get_odd_collatz(n)`
Positive integer `n`.  Follow the Collatz sequence from `n` until 1 (inclusive;
`Collatz(1) == [1]`), collect all odd terms, and return them sorted in
increasing order.  `n` up to 1000 is tested; unsorted results or omission of 1
fail.  Output must be `list[int]`.

### P124 `valid_date(date)`
A valid date has three hyphen-separated integer components `month-day-year`,
with month 1..12 and a day limit of 31 for months 1,3,5,7,8,10,12, 30 for
months 4,6,9,11, and 29 for month 2.  Leap-year logic is **not** applied: the
statement allows February 29 in every year.  Empty strings, wrong separators,
non-numeric components, the wrong number of components, month 0/13, day 0,
February 30, April 31 and similar are rejected.  Non-zero-padded month/day or
shortened years are not used as inputs because the statement's examples do not
establish whether padding is required; the tested set is chosen so that strict
and lenient parsers agree.  Output must be exactly `bool`.

### P126 `is_sorted(lst)`
Non-negative integer lists.  The list must be non-decreasing, and no value may
occur three or more times ("more than 1 duplicate"); `[1,2,2,3,3,4]` is `True`
while `[1,2,2,2,3,4]` is `False`.  Empty and singleton lists are `True`.
Output must be exactly `bool`.

### P127 `intersection(interval1, interval2)`
Closed integer intervals `(start, end)` with `start <= end`.  The intersection
length is `min(end1,end2) - max(start1,start2)` when the intervals overlap
(touching gives length 0).  Return `"YES"` iff that length is a prime number;
otherwise, including disjoint intervals, return `"NO"`.  Thus
`((1,3),(2,4)) -> "NO"` (length 1) and `((-3,-1),(-5,5)) -> "YES"` (length 2).
Adding 1 to the length is rejected.  Output must be exactly `str`.

### P128 `prod_signs(arr)`
Empty input returns `None`.  Otherwise return
`sum(abs(v) for v in arr) * product_of_signs`, where a zero makes the product
0.  Examples: `[1,2,2,-4] -> -9`, `[0,1] -> 0`, `[1,-1] -> -2`.  Output must be
`None` for the empty list and exactly `int` otherwise.

### P135 `can_arrange(arr)`
Return the largest **0-based** index `i` with `arr[i] < arr[i-1]`, or `-1` if
none.  `[1,2,4,3,5] -> 3`; `[1,2,3] -> -1`; `[3,2,1] -> 2` (the largest, not
the first, descent).  Arrays have distinct integer values.  Output must be
exactly `int`.
