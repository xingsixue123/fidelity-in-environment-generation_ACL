# Grader Decisions

## Execution and isolation

- Every submission is run once in a fresh `sys.executable` subprocess, never in
  the grader process.  The source is compiled and executed only in that child.
- The child runs with stdin, stdout and stderr redirected away, in a temporary
  working directory.  A new process session is created so a timeout can kill
  the submission and any children it spawned.
- The total subprocess timeout is 6 seconds.  Syntax/import errors, missing or
  non-callable functions, exceptions, non-finite or unsupported return values,
  timeouts, `os._exit`, and malformed result data all produce `FAIL`.
- Test calls are made in the child and their values are returned through a
  small JSON encoding.  The parent never unpickles child-produced data; pickle
  is only used parent-to-child for passing immutable test arguments.
- `verify` is guarded so an internal problem, an unknown task id, or a bad call
  returns `FAIL` rather than propagating an exception.

## Comparison rules

- Booleans must be actual booleans.  `None` must be exactly `None`.  Strings are
  compared exactly.  A tuple result is required where the statement asks for a
  tuple; a list result is required where it asks for a list.
- Integer results must be integers (not booleans or floats) and are compared
  exactly.  Float results use `math.isclose` with `rel_tol=1e-9` and
  `abs_tol=1e-9`.  Lists and tuples are compared recursively.
- Returned values must be finite built-in values (or numpy scalar values that
  normalize to them).  Printing is allowed and ignored; output size and nesting
  are bounded to avoid pathological results.

## Per-task input domains and checks

### P000 `has_close_elements`
Lists may be empty or have one element, contain negative and duplicate floats,
and thresholds may be zero.  “Closer than” is strict: a pair with distance
exactly equal to the threshold is not close.  Tests include negative values,
duplicate values, and exact-boundary distances.

### P002 `truncate_number`
Inputs are positive floats, including values below 1 and values with a large
integer part.  The expected result is `number - int(number)`, compared as a
float with the tolerance above.

### P006 `parse_nested_parens`
Groups are whitespace-separated balanced parenthesis strings.  The empty string
yields `[]`; extra surrounding/internal whitespace is treated as a separator.
Empty parentheses have depth 1, unlike a group with no parentheses.

### P009 `rolling_max`
Inputs are lists of integers, possibly empty and possibly negative.  The result
has one entry per input entry and keeps the maximum seen so far.

### P022 `filter_integers`
Inputs may contain arbitrary Python values.  Integers are separated from floats,
strings, mappings, lists, and `None`.  Boolean values are deliberately not used
because Python treats `bool` as a subclass of `int`, and the statement does not
settle which interpretation is intended for booleans.

### P023 `strlen`
Inputs are Python strings, including the empty string, newlines, and non-ASCII
characters.  Length is Python's string length in code points.

### P032 `find_zero`
Inputs have an even number of integer coefficients and a nonzero highest-degree
coefficient, so they define an odd-degree polynomial with a real root.  Any real
root is acceptable; the grader evaluates the original polynomial with Horner's
method and accepts a returned value when the residual is at most
`1e-6 * max(1, sum(abs(c_i) * abs(x)**i))`.  This also accepts a valid root when
the polynomial has several roots.  Non-real, non-finite, and non-numeric returns
fail.

### P039 `prime_fib`
The input is a positive index.  The first ten Fibonacci numbers that are prime
are checked: 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, and 433494437.

### P052 `below_threshold`
The empty list is vacuously true.  “Below” is strict, so a value equal to the
threshold makes the result false.  Negative values and empty lists are covered.

### P063 `fibfib`
Non-negative indices from 0 through 100 are checked against the stated
recurrence.  The larger cases require a memoized, iterative, or otherwise
efficient implementation; an exponential recursion will time out.

### P076 `is_simple_power`
`x` and `n` are positive integers.  Tests include `x == 1`, `n == 1`, exact
powers, near misses, bases larger than `x`, and larger powers such as
`1024 = 2**10` and `1000 = 10**3`.

### P099 `closest_integer`
The input is a string representing a finite number.  Ordinary decimal strings,
leading plus/zeroes, and scientific notation are accepted.  Exact half-way
values round away from zero, for both positive and negative values; all other
values round to the nearest integer.

### P102 `choose_num`
`x` and `y` are positive integers.  The result is the greatest even integer in
the inclusive interval, or `-1` when there is none.  Reversed and singleton
intervals are included.

### P112 `reverse_delete`
Inputs are strings, including empty strings and repeated characters.  All
characters occurring in `c` are removed from `s`; the tuple contains the
remaining string and whether that string is a palindrome.  Matching is
case-sensitive.

### P123 `get_odd_collatz`
The input is a positive integer.  The Collatz sequence continues until 1, the
odd terms are deduplicated, and the result is sorted increasing.  Small values,
powers of two, and 27 are covered.

### P124 `valid_date`
Strings must have exactly the shape `mm-dd-yyyy`: two digit month, two digit day,
four digit year, and hyphens in the two fixed positions.  Calendar rules follow
the written statement: month is 1–12, months have their stated maximum lengths,
and February permits 1–29 in every year (no leap-year adjustment was specified).
In particular, `04-30-2020` and `02-29-2019` are valid.  Years are not given a
separate numeric range beyond being four digits.

### P126 `is_sorted`
Inputs are lists of non-negative integers.  Values must be in nondecreasing
order, and no value may occur more than twice.  Empty and singleton lists are
sorted.  Both order violations and three equal values fail.

### P127 `intersection`
Each input is a closed integer interval `(start, end)` with `start <= end`.
Following the statement's example, intersection length is `end - start`, not an
inclusive count.  A touching endpoint therefore has length 0 and is not prime.
Non-overlapping intervals return `"NO"`.  Results are exactly `"YES"` or `"NO"`.

### P128 `prod_signs`
Inputs are integer lists.  The magnitude sum is multiplied by the product of all
signs (1, -1, or 0).  An empty list returns `None`; a zero anywhere makes the
result 0.  Single-element, all-negative, mixed-sign, and zero-containing cases
are covered.

### P135 `can_arrange`
Input lists contain no duplicate values.  The result is the largest index `i >= 1`
where `arr[i] < arr[i-1]`, or `-1` when no such index exists.  Empty, singleton,
negative, and multiple-descent lists are included.
