# Grader decisions

## Execution model

- `verify(task_id, code)` rejects unknown task ids and non-string input.
- The submission is written to a temporary directory and imported by a fresh
  `sys.executable` process.  It is never imported or `exec`ed by the parent process.
- The worker has an 8 second wall-clock limit.  On timeout the whole process group is
  killed and the result is `FAIL`.  Syntax errors, import-time errors, missing or
  non-callable functions, exceptions, infinite loops, and failed output comparisons are
  all `FAIL`.
- Submission output is sent to `/dev/null`; the worker communicates its verdict through
  a private JSON file so prints cannot affect grading.
- Each test call receives a deep copy of its arguments.  This prevents a submission that
  mutates an input from changing later tests.
- Lists/tuples are compared recursively with normal Python equality.  Booleans, integers,
  strings, `None`, and tuple/list shape are therefore significant.  Float results use a
  relative tolerance of `1e-9` (an expected zero must be exactly zero).
- A correct solution may define helpers, imports, classes, and extra top-level code, but
  the requested function must be present and callable.

## Per-task choices

**P000 `has_close_elements`** - Valid inputs are lists of real numbers (including empty
and singleton lists) and real thresholds.  "Closer than" is strict: equality with the
threshold is false.  Tests include negative numbers, zero, negative thresholds, and
non-adjacent pairs.

**P002 `truncate_number`** - Inputs are positive finite floats, including very small
subnormal values.  The expected result is `number - int(number)`.  Float comparison uses
the tolerance above.

**P006 `parse_nested_parens`** - Groups are balanced parenthesis strings separated by
whitespace; empty input returns `[]`.  `.split()` behavior is expected, so repeated or
leading/trailing spaces are allowed.

**P009 `rolling_max`** - Empty and negative lists are valid.  The result is the cumulative
maximum so far, preserving length and order.

**P022 `filter_integers`** - Only objects whose type is `int` are retained.  In
particular, `bool` values are excluded even though `bool` subclasses `int`.  Floats,
strings, `None`, dictionaries, and lists are excluded; order and duplicates are preserved.

**P023 `strlen`** - Inputs are arbitrary Python strings, including empty, newline, and
non-ASCII strings.  The expected value is Python's `len`, i.e. Unicode code-point count.

**P032 `find_zero`** - Inputs have an even number of coefficients and a nonzero leading
(highest-degree) coefficient, as stated.  Any real zero is acceptable; a specific root is
not required when several exist.  A returned finite number is checked by evaluating the
polynomial with Horner's method.  The residual bound is
`1e-8 * sum(|c_i| * |x|^i) + 1e-12 * max|c_i|`, which allows normal numerical root-finder
error without allowing arbitrary non-roots.  Booleans, complex values, and non-numbers are
rejected.

**P039 `prime_fib`** - Tested for `n = 1..12`, including the large twelfth value
`99194853094755497`.  This requires an efficient primality test; exhaustive trial division
through the final value will time out.

**P052 `below_threshold`** - Valid inputs include empty lists and negative numbers.  An
empty list returns `True`.  "Below" is strict, so equality with the threshold makes the
answer `False`.

**P063 `fibfib`** - Tests include base cases, `n = 57` (the example's large case), and
`n = 100`.  An exponential recursive implementation will time out.  Negative `n` is not
tested because the statement does not define it.

**P076 `is_simple_power`** - The exponent is a nonnegative integer.  Positive and negative
bases are tested, with `(-2)^1 = -2`, `(-2)^2 = 4`, and similar cases.  The conventions
`x**0 = 1`, `1` is a power of every tested base, base `1` cannot produce another value,
and `0**0 = 1` are used.  Base `1` with `x != 1`, and base `-1` with `|x| != 1`, are false.

**P099 `closest_integer`** - Inputs are strings accepted by `float()`.  The reference
behavior converts to binary float first, then rounds to nearest with exact ties away from
zero.  This matters for very long decimal strings: for example the huge negative example
rounds to the representable float's integer value, not to the exact decimal integer.
Scientific notation and surrounding whitespace accepted by `float()` are allowed.

**P102 `choose_num`** - Endpoints are positive integers.  `x > y` returns `-1`; otherwise
the largest even integer in the closed range is returned, or `-1` if there is none.  This
includes singleton ranges and reversed ranges.

**P112 `reverse_delete`** - `s` and `c` are arbitrary strings.  Every character occurring
in `c` is removed from `s`; order is preserved.  The result is returned as a tuple
`(string, is_palindrome)`.  The empty string counts as a palindrome.

**P123 `get_odd_collatz`** - `n` is a positive integer.  The full Collatz trajectory
through `1` is generated, odd terms are collected, and the result is sorted increasing
without duplicates.  Tests include very large integers (about `10^34`); converting to
float is not acceptable.

**P124 `valid_date`** - Exactly `mm-dd-yyyy` with ASCII digits and fixed field widths is
required.  There is no year-range rule beyond four digits, so `0000` is accepted.  Month
and day ranges follow the statement literally; February allows days 1 through 29 in every
year (no leap-year calculation).  Extra hyphens, slashes, spaces, wrong widths, month 0/13,
and day 0 are rejected.

**P126 `is_sorted`** - Inputs are nonnegative integer lists.  Empty and singleton lists are
sorted.  Values must be nondecreasing, and no value may occur more than twice; a third
occurrence returns `False` even if the list is ordered.

**P127 `intersection`** - Intervals are closed and may be tuples or two-element lists with
integer endpoints and `start <= end`.  The intersection length is `end - start` (so a
single shared point has length 0).  Disjoint intervals return `"NO"`; otherwise the answer
is `"YES"` exactly when that length is prime.  Large lengths around two billion are tested,
so prime checking must use a square-root method rather than looping to the endpoint.

**P128 `prod_signs`** - Inputs are integer lists.  Empty input returns `None`.  The result
is `sum(abs(x))` times the product of signs (`-1`, `1`, or `0`); any zero makes the result
zero.

**P135 `can_arrange`** - Arrays contain distinct integers and are not necessarily already
sorted.  Return the largest index `i >= 1` for which `arr[i] < arr[i-1]`, or `-1` when no
such index exists.  Empty and singleton arrays return `-1`.

## Testing

The delivered grader was exercised against all 60 submissions in the supplied `examples/`
directory and reproduces 58 verdicts.  The two P032 differences are deliberate choices
about numerical roots: supplied submission 1 is accepted here because its returned value
has a negligible polynomial residual, while the sample labeled it FAIL under an
unstated stricter comparison; supplied submission 3 is rejected here because it computes
nested squares rather than evaluating the polynomial and does not return a zero.
