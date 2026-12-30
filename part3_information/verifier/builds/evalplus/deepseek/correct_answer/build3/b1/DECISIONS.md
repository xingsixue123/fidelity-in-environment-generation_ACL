# Grading decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  It never
raises.  An unknown task id, non-string code, missing function, import/syntax
error, exception during a call, or a timeout all produce `"FAIL"`.

Correctness is judged against the problem statements below; the supplied
reference solutions are not used as an oracle and are not required to pass.

## Execution model

- The submitted source is written to a temporary file and imported by a
  fresh `sys.executable` subprocess.  The grader process never executes or
  `exec`s submitted code.
- The child receives its payload (test cases, function name, result-file path,
  and a random token) on stdin.  It then redirects stdin/stdout/stderr away
  from the submission, so printing cannot corrupt the answer channel.  The
  child reports success by writing `{"token": ..., "pass": true}` to a result
  file; the grader checks the token.
- Each call runs one subprocess.  Default timeout is 10 seconds; P039 gets 12
  seconds.  On timeout the process group is killed and the result is `"FAIL"`.
- No network or extra packages are used.  There are no data files.

## Comparison rules

- `exact`: result must have the right type and value.  In particular, a bool
  is not accepted where an int is expected, and a tuple is not accepted where
  a list is expected.  Integer-like objects with `__index__` are accepted for
  integer results; float-like numeric objects are accepted for float results.
- Floats are compared with relative tolerance `1e-9`: `|got - expected| <=
  1e-9 * max(1, |expected|)`; NaN and infinity are rejected.
- Lists are compared element by element with the `exact` rules.  Tuples (only
  P112) are compared element by element and must be tuples.
- `None` is accepted only where explicitly expected (P128 empty input).

## Per-task decisions

### P000 `has_close_elements`
Input: any list of real numbers (empty allowed), any real threshold (negative
allowed).  Output must be a bool.  PASS iff some pair `i < j` has
`abs(numbers[i] - numbers[j]) < threshold`.  The comparison is strict: a pair
exactly `threshold` apart is not close.  Empty or singleton lists return
`False`.

### P002 `truncate_number`
Input: finite positive real number.  Expected value is `number - int(number)`,
i.e. the fractional part.  For positive inputs `int` truncates toward zero,
which equals the floor.  Compared as a float with relative tolerance `1e-9`.

### P006 `parse_nested_parens`
Input: a string of balanced-parenthesis groups separated by whitespace
(including multiple spaces); empty/whitespace-only input is allowed.  Groups
are split on arbitrary whitespace.  For each group the result is the maximum
nesting depth reached in that group; concatenated balanced pairs such as
`"()()"` form one group with depth 1.  Exact list of ints is required.

### P009 `rolling_max`
Input: any list of ints, including empty and negative values.  Output is the
list of prefix maxima (`max(numbers[:i+1])` for each position).  Empty list
gives `[]`.  Exact list of ints.

### P022 `filter_integers`
Input: any list of Python values.  Keep only values whose type is exactly
`int`; floats, strings, containers, `None`, and booleans are excluded (a bool
is not treated as an integer value for this task, matching `type(x) == int`).
Exact list of ints.

### P023 `strlen`
Input: any string, including empty and non-ASCII strings.  Return `len(string)`
(counting Python string code points).  Exact int; long strings (1000 chars)
are included.

### P032 `find_zero`
Input: a list of numeric coefficients `xs` of even length whose highest-index
(non-zero) coefficient is non-zero, i.e. an odd-degree real polynomial.  Any
real `x` with `poly(xs, x) = sum(xs[i] * x**i) = 0` is correct; the statement
allows any one root when several exist.

A result is accepted if either:
- the relative residual is small:
  `|sum(xs[i]*x**i)| <= 1e-4 * max(1, sum(|xs[i]| * max(1,|x|)**i))`; or
- `x` is within `0.0050001` of one of the known real roots of that test
  polynomial (a value that rounds to two decimal places to a root, matching
  the doctest style).

The result must be a finite real number.  Test polynomials include
`[1, 2]`, `[-6, 11, -6, 1]`, `[2, 3]`, `[-8, 0, 0, 1]`,
`[1, 0, 0, 1]`, `[0, -1, 0, 1]`, `[-2, 1, 0, 0, 0, 1]`,
`[6, -11, 6, -1]`, and `[0, 1]`.

### P039 `prime_fib`
Input: positive integer `n`.  Return the `n`-th Fibonacci number that is
prime (2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073 for
`n = 1..11`).  Tests use `n = 1..11`.  Exact int.  Timeout 12 seconds.

### P052 `below_threshold`
Input: list of numbers and a numeric threshold.  PASS iff every element is
strictly less than the threshold.  An element equal to the threshold makes the
answer `False`; an empty list gives `True`.  Exact bool.

### P063 `fibfib`
Input: non-negative integer `n`.  Sequence: `fibfib(0)=0`, `fibfib(1)=0`,
`fibfib(2)=1`, and `fibfib(n)=fibfib(n-1)+fibfib(n-2)+fibfib(n-3)`.  Exact
int.  Tests include `n = 100`, so an exponential recursive implementation
will time out; the problem explicitly asks for an efficient computation.

### P076 `is_simple_power`
Input: positive integers `x` and `n`.  PASS iff `x == n**k` for some
non-negative integer `k`.  In particular `x == 1` is always a simple power
(`k = 0`), including `n == 1`; for `n == 1` and `x > 1` the answer is `False`.
Exact bool.

### P099 `closest_integer`
Input: a string that `float()` (or an exact decimal parser) can interpret as a
finite number.  Return the nearest int; on an exact tie (fractional part
exactly `0.5`) round away from zero (`"14.5" -> 15`, `"-14.5" -> -15`,
`"0.5" -> 1`, `"-0.5" -> -1`).  Python's bankers rounding is therefore
incorrect on ties.  Exact int.

### P102 `choose_num`
Input: positive integers `x` and `y` (the reference implementation uses
`range`, so the intended domain is integers).  Return the largest even integer
in `[x, y]` inclusive, or `-1` if there is none (including `x > y`).  Exact
int.

### P112 `reverse_delete`
Input: two strings `s` and `c`.  Remove from `s` every character that occurs
anywhere in `c` (case-sensitive), then return `(result, result == result[::-1])`
as a tuple `(str, bool)`.  Removal of all characters gives `("", True)`.

### P123 `get_odd_collatz`
Input: positive integer `n`.  Follow the Collatz sequence from `n` until it
reaches 1, collect the distinct odd terms (including `n` if odd and including
1), and return them sorted increasingly.  Examples: `n=1 -> [1]`,
`n=5 -> [1, 5]`, `n=27` produces the long list in the tests.  Exact list of
ints.

### P124 `valid_date`
Input: any string.  PASS iff it is exactly `mm-dd-yyyy` with two digits for
month, two for day, four for year; month in 1..12; and day in `1..31` for
months 1,3,5,7,8,10,12, `1..30` for months 4,6,9,11, and `1..29` for February.
No leap-year logic is applied: February 29 is accepted in every year, because
the stated rule caps February at 29 without a leap-year exception.  Empty
strings, other separators, spaces, and non-digit characters fail.  Exact bool.

### P126 `is_sorted`
Input: list of non-negative integers (empty allowed, duplicates allowed).
PASS iff the list is non-decreasing and no value occurs more than twice.
Examples: `[1,2,2,3,3,4] -> True`, `[1,2,2,2,3,4] -> False`.  Exact bool.

### P127 `intersection`
Input: two closed integer intervals `(start, end)` with `start <= end`.
Let `lo = max(starts)` and `hi = min(ends)`.  If `hi <= lo` there is no
positive-length intersection (touching at one point has length 0), so the
answer is `"NO"`.  Otherwise the intersection length is `hi - lo`; return
`"YES"` exactly when that length is prime, else `"NO"`.  Example:
`(1,5)` and `(2,6)` intersect in length 3 -> `"YES"`; `(0,10)` and `(2,4)`
intersect in length 2 -> `"YES"`.  Exact uppercase string.

### P128 `prod_signs`
Input: list of ints, including empty.  Empty input returns `None`.  Otherwise
compute `sum(abs(x))` times the product of signs, where each positive number
has sign `+1`, each negative number `-1`, and any zero makes the sign product
`0`.  Exact int (or `None` for empty input).

### P135 `can_arrange`
Input: list of distinct integers (empty allowed; the statement guarantees no
duplicates).  Return the largest index `i >= 1` such that
`arr[i] < arr[i-1]` (the element is not greater than or equal to its
predecessor), or `-1` if no such index exists.  Indices are 0-based; the
example `[1,2,4,3,5] -> 3` confirms this.  Exact int.
