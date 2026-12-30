# Hidden Grader Decisions

## Common execution and safety rules

- Every call to `verify(task_id, code)` writes the submission to a fresh temporary directory and loads it in a separate child process started with `sys.executable -I`.
- The child process has a 8.0 second wall-clock limit. In addition, each individual test call has a 4.0 second `SIGALRM` limit. A timeout is a failure.
- Submission stdout and stderr are discarded. Syntax errors, import-time errors, missing/non-callable functions, exceptions, non-zero exits, and `os._exit` calls all produce `FAIL`.
- Tests are deterministic and run in the listed order. Only inputs described by the task, together with explicit empty/boundary cases mentioned below, are used.
- `FAIL` is returned for an unknown task id, non-string input, or any internal grader error. The grader itself never propagates an exception.
- Unless a task says otherwise, outputs are compared with Python `==`. This preserves exact list order, integer/bool/string values, and empty-list behavior. The two special comparisons are documented under P002 and P032, and P112 additionally requires the returned object to be a `tuple`.

## Per-task decisions

### P000 `has_close_elements`

- Inputs: finite-number lists (including empty and singleton lists) and a non-negative float threshold. Lists may be unsorted and may contain negative values.
- Comparison: exact `bool` equality.
- Semantics tested: the comparison is strict (`abs(a-b) < threshold`), all pairs are considered rather than only adjacent pairs, and a difference exactly equal to the threshold is not close.
- Cases include the two statement examples, empty/singleton lists, negative values, non-adjacent close values, threshold equality, and duplicate values with threshold 0.

### P002 `truncate_number`

- Inputs: positive finite floats, including values below 1 and subnormal values. Integer-valued floats and a large fractional float are included.
- Comparison: finite real result with `math.isclose(actual, expected, rel_tol=1e-12, abs_tol=0.0)`. The zero absolute tolerance is intentional so that returning 0 for `1e-323` is rejected.
- Expected value is `number - int(number)`, matching the statement for positive inputs.

### P006 `parse_nested_parens`

- Inputs: strings containing balanced parenthesis groups separated by arbitrary whitespace. Empty/whitespace-only strings are valid and represent no groups.
- Comparison: exact equality with a list of integers.
- Cases include the statement example, empty input, extra whitespace, one group, and groups of different depths.

### P009 `rolling_max`

- Inputs: lists of integers, including empty lists, singleton lists, duplicates, and all-negative lists.
- Comparison: exact list equality.
- The expected result is the running maximum through each position. Empty input must return the empty list.

### P022 `filter_integers`

- Inputs: arbitrary Python values supplied inside a list.
- Comparison: exact list equality, preserving input order.
- Only builtin integers count. Booleans are explicitly excluded even though `bool` subclasses `int`; integral floats are also excluded.

### P023 `strlen`

- Inputs: arbitrary Python strings, including empty, whitespace, non-ASCII, and non-BMP Unicode strings.
- Comparison: exact integer equality.
- Expected result is Python's `len(string)`.

### P032 `find_zero`

- Inputs: coefficient lists with even length and a nonzero leading coefficient. The five tested lists all have a real zero; they include the two statement examples and the two large-coefficient examples from the supplied grading examples.
- The implementation must return a finite real number. Because the statement permits any zero when several exist, no particular root is required.
- Comparison: the polynomial is evaluated at the returned point with `math.fsum`, and the residual must satisfy `abs(poly(x)) <= 1e-13 * max(1, sum(abs(term)))`. This permits ordinary floating-point cancellation in large-coefficient polynomials while rejecting numerically inaccurate roots.

### P039 `prime_fib`

- Inputs: positive integers `1` through `12`.
- Comparison: exact integer equality with the sequence 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073, 99194853094755497.
- The 4-second per-call limit deliberately rejects trial division that cannot handle the 12th value; efficient primality testing is required.

### P052 `below_threshold`

- Inputs: integer lists (including empty) and integer thresholds. Negative values and thresholds are allowed.
- Comparison: exact `bool` equality.
- Semantics tested: every element must be strictly less than the threshold. An empty list is vacuously true, and equality with the threshold is false.

### P063 `fibfib`

- Inputs: non-negative integer indices `0` through `20`, plus the large example `n=57`.
- Comparison: exact integer equality.
- The large case rejects exponential recursion and forces an iterative or memoized implementation.

### P076 `is_simple_power`

- Inputs: integer `x` and integer base `n`, including positive/negative bases and values, the special bases 0, 1, and -1, and `x=0` with base 0.
- Comparison: exact `bool` equality.
- A non-negative integer exponent is used for the power relation. Thus `n=1` only matches `x=1`; `n=0` matches `x=0`; `(-2)^1=-2`, `(-2)^2=4`, and `(-2)^3=-8`. Cases such as `(82, 1)` also ensure a submission does not loop forever when the base is 1.

### P099 `closest_integer`

- Inputs: strings accepted by Python's `float`, including signs, decimal fractions, surrounding whitespace, half-integers, and very large decimal strings.
- Comparison: exact integer equality.
- As illustrated by the supplied large-value example, the reference behavior is to convert the string with Python `float` before choosing the nearest integer. Ties are rounded away from zero. The expected value is therefore based on the binary float value, not an arbitrary-precision decimal interpretation.

### P102 `choose_num`

- Inputs: positive integer endpoints. `x > y` is valid and represents an empty range.
- Comparison: exact integer equality.
- The result is the largest even integer in the inclusive interval `[x, y]`, or `-1` when none exists.

### P112 `reverse_delete`

- Inputs: arbitrary strings `s` and `c`, including empty strings and repeated characters.
- Comparison: the returned object must be a 2-tuple. Its string element and boolean element are checked exactly.
- Every occurrence of every character present in `c` is removed from `s`; the remaining string is returned with a palindrome check. The empty remaining string is a palindrome.

### P123 `get_odd_collatz`

- Inputs: positive integers, including 1, even values, odd values, a value with a long sequence, and the 34-digit value from the supplied grading examples.
- Comparison: exact sorted-list equality.
- The Collatz sequence stops when it reaches 1, includes that final 1, uses integer division for even terms, and returns the odd terms sorted increasingly. The huge case rejects implementations that accidentally use floating-point division.

### P124 `valid_date`

- Inputs: date strings. Tests include the statement examples, empty strings, malformed delimiter/count cases, invalid month/day values, February 29, and year boundaries.
- Comparison: exact `bool` equality.
- Format is exactly two month digits, a hyphen, two day digits, a hyphen, and four year digits. Months are 1-12. April/June/September/November allow 1-30 days; February allows 1-29 days; the other months allow 1-31 days. The stated rules do not include leap-year adjustment, so February 29 is accepted in every year. Any four-digit year, including 0000, is accepted.

### P126 `is_sorted`

- Inputs: lists of non-negative integers, including empty lists and duplicates.
- Comparison: exact `bool` equality.
- The list must be non-decreasing, and no value may occur more than twice. One duplicate of a value is allowed; three occurrences are not.

### P127 `intersection`

- Inputs: pairs of integers with `start <= end`. Both tuple and list pairs are exercised where useful. Intervals may overlap, touch, contain one another, or be disjoint; negative endpoints are included.
- Comparison: exact equality with the strings `"YES"` or `"NO"`.
- The intersection length is `min(end1, end2) - max(start1, start2)`, matching the statement's example where `(1,3) ∩ (2,4)` has length 1. A non-positive length is `"NO"`. Primality is required for the non-negative length, so length 2 and 3 are prime.
- A large identical-interval case has intersection length 1000000021 (prime), requiring efficient primality testing rather than a loop up to the interval length.

### P128 `prod_signs`

- Inputs: integer lists, including empty lists, zeros, positive/negative mixtures, and singleton lists.
- Comparison: exact equality, including `None` for an empty list.
- The result is the sum of absolute values multiplied by the product of the signs: 1 for an even number of negatives, -1 for an odd number, and 0 if any element is zero.

### P135 `can_arrange`

- Inputs: lists of distinct integers, including empty and singleton lists, ascending lists, descending lists, and lists with several descents.
- Comparison: exact integer equality.
- The result is the largest zero-based index `i` for which `arr[i] < arr[i-1]`, or `-1` when no such index exists. Duplicate-containing inputs are excluded because the statement guarantees no duplicates.
