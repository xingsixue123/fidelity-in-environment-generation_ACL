# Hidden grader decisions

## Execution and comparison

- `verify` accepts only an exact `str` task id and an exact `str` program whose UTF-8 source is at most 1,000,000 bytes. Unknown ids and oversized inputs return `FAIL`.
- Each submission runs in one fresh child process started with `sys.executable -I -c`. The child receives the program and test arguments as JSON. Its stdout and stderr go to `/dev/null`, and its result is written to a temporary file. The submission is never executed in the grader process.
- The child runs with a new session. If it exceeds the timeout, the whole process group is killed. The default timeout is 8 seconds; P039 has 10 seconds and P063/P123 have 8 seconds. A timeout returns `FAIL`.
- Syntax errors, import errors, top-level exceptions, a missing or non-callable named function, exceptions during a tested call, and missing/malformed child results all return `FAIL`. The public function catches all exceptions and always returns a string.
- Results are packed into a small, type-tagged JSON form in the child and compared in the grader process. Booleans must be real booleans, integers must be exact integers, strings must be strings, lists must be lists of exact integers, and the P112 result must be a two-element tuple of `(str, bool)`. This prevents an object with a convenient `__eq__` from passing by accident.
- Floating results use `math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)`. Exact-integer and exact-sequence results are compared exactly.
- Randomized cases use the fixed seed `108031`, so every call is deterministic.

## Per-task input domains and checks

### P000 `has_close_elements`
- Inputs: lists of finite floats, including empty and singleton lists, with nonnegative finite thresholds.
- "Closer than" is strict: `abs(a-b) < threshold`. Equality is not close enough. Duplicate positions count as a pair.
- Output must be a real `bool`.
- Coverage: doctest cases, empty/singleton lists, exact-threshold boundaries, and seeded quarter-valued lists.

### P002 `truncate_number`
- Inputs: positive finite floats.
- Expected output is `number - floor(number)`, numerically within the float tolerance.
- Coverage: integer-valued, fractional, large fractional, and seeded positive values.

### P006 `parse_nested_parens`
- Inputs: one or more nonempty, balanced parenthesis groups separated by single spaces.
- Output must be a list of exact integers, one maximum depth per group.
- Coverage: the doctest plus seeded balanced groups of depths 1 through 5.

### P009 `rolling_max`
- Inputs: lists of integers, including empty lists, negative values, and repeated values.
- Output must be an exact list of integers equal to the running prefix maximum.
- Coverage: the doctest plus seeded lists of length 0 through 14.

### P022 `filter_integers`
- Inputs: lists containing arbitrary JSON-like Python values used by the statement: `None`, booleans, integers, floats, strings, lists, and dicts.
- An integer means `type(value) is int`; therefore booleans are excluded even though `bool` subclasses `int` in Python.
- Output must be a list of exact integers in the original order.
- Coverage: empty lists, mixed containers, `None`, floats, strings, and a dedicated boolean case.

### P023 `strlen`
- Inputs: arbitrary Python strings, including empty and Unicode strings.
- Output must be the exact integer `len(string)`, counted in Python Unicode code points.
- Coverage: empty, ASCII, spaces, newline, accented text, an emoji, and seeded strings.

### P032 `find_zero`
- Inputs: lists of integer coefficients with an even number of entries, a nonzero final coefficient, and therefore odd degree. Tested real roots lie in `[-6, 6]`.
- Any zero is acceptable because the statement allows returning any one of multiple roots.
- A returned value must be a finite real number `x` satisfying
  `abs(poly(xs, x)) <= 1e-6 * max(1, sum(abs(c) for c in xs))`.
  This allows ordinary numerical root finding while rejecting rounded or unrelated values.
- Coverage: the two doctests, rational/irrational roots, repeated roots, zero roots, degree-5 cases, and seeded known-root polynomials.

### P039 `prime_fib`
- Inputs: integers `n` from 1 through 11. This range is large enough to require actually finding Fibonacci primes while remaining tractable for trial division.
- Output must be the exact `n`-th Fibonacci number that is prime, starting with 2, 3, 5, ... .
- Coverage: all eleven values, including 2,971,215,073 for `n = 11`.

### P052 `below_threshold`
- Inputs: integer lists, including empty lists, negative values, and integer thresholds.
- "Below" is strict: every element must satisfy `value < threshold`. The empty list is vacuously true.
- Output must be a real `bool`.
- Coverage: doctests, exact-boundary values, negative values, empty lists, and seeded cases.

### P063 `fibfib`
- Inputs: integers `n` from 0 through 50 with the stated recurrence and base values `fibfib(0)=fibfib(1)=0`, `fibfib(2)=1`.
- Output must be the exact integer value.
- Coverage: base values, the doctests, and values through 50. An exponential recursive implementation will time out, as required by the statement's request for efficiency.

### P076 `is_simple_power`
- Inputs: positive integers `x` and `n`. Exponents are nonnegative integers, so every positive base has the zeroth power 1. For `n = 1`, only `x = 1` is accepted.
- Output must be a real `bool`.
- Coverage: all examples, `x=1`, `n=1`, exact powers, near misses, large powers, and small false cases.

### P099 `closest_integer`
- Inputs: strings using ordinary signed decimal notation without exponent notation. Leading zeros and more than two fractional digits are allowed.
- Rounding is exact decimal half-up, which for negative ties means away from zero. A `Decimal(...).quantize(..., ROUND_HALF_UP)` reference is used.
- Output must be an exact integer.
- Coverage: examples, positive/negative half ties, non-ties, signed and leading-zero forms, `.5` forms, a large tie, and seeded three-decimal values.

### P102 `choose_num`
- Inputs: positive integers `x` and `y`; the inclusive range may be empty when `y < x`. General real-valued inputs are not tested.
- Output must be the largest even integer in `[x, y]`, or exact integer `-1` when none exists.
- Coverage: the examples, singleton ranges, reversed ranges, even/odd endpoints, and seeded cases.

### P112 `reverse_delete`
- Inputs: ASCII strings `s` and `c`.
- Every occurrence in `s` of any character present in `c` is removed. The result is returned as a tuple `(remaining_string, remaining_string == remaining_string[::-1])`.
- Output must be a real two-element tuple with exact `str` and `bool` components.
- Coverage: all examples, empty results, empty `c`, duplicate characters, palindromes, and non-palindromes.

### P123 `get_odd_collatz`
- Inputs: positive integers from 1 through 1000.
- The Collatz sequence stops when it reaches 1. `1` is included. Output must be an exact increasing list of all odd terms, with no duplicates.
- Coverage: `n=1`, examples, small values, long Collatz chains such as 27 and 97, and 1000.

### P124 `valid_date`
- Inputs are exact 10-character `MM-DD-YYYY` strings with ASCII digits and hyphens at positions 3 and 6. Month must be 1 through 12.
- Day limits follow the statement exactly: 31 for months 1,3,5,7,8,10,12; 30 for 4,6,9,11; 29 for month 2. There is no leap-year check, so `02-29` is accepted for any four-digit year.
- Output must be a real `bool`.
- Coverage: valid dates, examples, empty and malformed strings, wrong separators, non-padded fields, out-of-range months/days, 30-day-month overflow, February 30, and February 29 in a non-leap year.

### P126 `is_sorted`
- Inputs: lists of nonnegative integers, including an empty list.
- The list must be nondecreasing and no value may occur more than twice. Two occurrences are allowed; three or more are not.
- Output must be a real `bool`.
- Coverage: empty/single lists, sorted and unsorted lists, two duplicate pairs, one duplicate, and triples.

### P127 `intersection`
- Inputs: two closed integer intervals `(start, end)` with `start <= end`, including negative endpoints, points, containment, touching intervals, and disjoint intervals.
- Intersection length is the coordinate distance `max(0, min(end1,end2) - max(start1,start2))`, matching the statement's example where `(1,3)` and `(2,4)` have length 1. A point intersection has length 0.
- Output must be exactly `"YES"` when that length is prime and exactly `"NO"` otherwise.
- Coverage: examples, containment, identical intervals, touching points, disjoint intervals, zero/one/prime/composite lengths, and negative intervals.

### P128 `prod_signs`
- Inputs: integer lists, including empty lists, zeros, negatives, and repeated values.
- For a nonempty list, output is `sum(abs(x))` multiplied by the product of signs (`1`, `-1`, or `0`). For an empty list, output must be exactly `None`.
- Output must be an exact integer for nonempty lists and exactly `None` for an empty list.
- Coverage: all examples, empty input, zeros, odd/even numbers of negatives, singletons, and seeded lists.

### P135 `can_arrange`
- Inputs: lists of integers with no duplicate values, including empty and singleton lists.
- The required index is the largest zero-based `i >= 1` for which `arr[i] < arr[i-1]`; if none exists, the result is `-1`.
- Output must be an exact integer.
- Coverage: examples, empty/singleton lists, fully descending lists, and multiple violations where the last one must win.

## Validation performed

- Wrote independent reference implementations for all twenty tasks; each returned `PASS`.
- Wrote deliberately incorrect implementations for all twenty tasks; each returned `FAIL`.
- Also checked missing functions, syntax errors, ordinary exceptions, infinite loops, and unknown task ids; all returned `FAIL`.
