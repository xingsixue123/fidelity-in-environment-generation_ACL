# Hidden grader decisions

## Execution model

- `verify` is a thin coordinator. It writes the submission and a JSON test job to a fresh temporary directory, then runs a small worker with `sys.executable -I` in a new process group.
- Submitted code is compiled and executed only inside that worker, never in the grader process.
- Standard output and standard error are discarded. The worker reports its verdict through a result file, so ordinary printing by a submission is harmless.
- The worker executes with `__name__ == "__submission__"`, so a conventional `if __name__ == "__main__":` block is not run merely because the file is being graded.
- The time limit is 6 seconds for the complete test set of one task. A timeout kills the whole process group and returns `FAIL`.
- Syntax errors, missing or non-callable target functions, exceptions, non-zero exits, absent/unreadable results, and timeouts all return `FAIL`.
- `verify` catches all exceptions itself. An unknown task id or non-string source also returns `FAIL`.
- All comparisons are made inside the worker against the fixed expectations below. Integer results must be integral and not `bool`; list and tuple results must have the stated container type; booleans must be actual booleans. Floating comparisons use `math.isclose` with relative tolerance `1e-9` and absolute tolerance `1e-12`, except for the independent polynomial-root check described for P032.
- Unless a task says otherwise, inputs are ordinary finite Python values, lists are mutable `list` instances, and results preserve the order required by the statement.

## Per-task input and output decisions

### P000 `has_close_elements`

- Inputs are finite `float`/int lists, possibly empty, and a finite numeric threshold.
- "Closer than threshold" is strict: a pair at exactly the threshold does not count. Equal values are close only when the threshold is greater than zero.
- The result must be a boolean.

### P002 `truncate_number`

- Inputs are positive finite floats (plus ordinary positive `int` values).
- The result is `number - int(number)`, compared as a float with tolerance. Values with more than two decimal places are included so rounding-to-two-decimals is not accepted.

### P006 `parse_nested_parens`

- Inputs are non-empty, well-formed, balanced parenthesis groups separated by single spaces. The empty string and malformed groups are not tested.
- Each group contributes its maximum nesting depth, with `()` having depth 1. The result is a list in input order.

### P009 `rolling_max`

- Inputs are integer lists, including empty lists, negatives, and duplicates.
- The output is the running maximum after each element. The empty list gives the empty list.

### P022 `filter_integers`

- Inputs are ordered lists of arbitrary non-boolean Python values.
- Only values whose exact type is `int` are kept; floats, numeric strings, containers, `None`, and similar values are discarded. Booleans are intentionally not used as a test input because Python treats them as an `int` subclass, making the intended treatment ambiguous.
- The original order is preserved and the output must be a list.

### P023 `strlen`

- Inputs are arbitrary Unicode strings, including empty strings and non-ASCII characters.
- The result is Python string length in code points via `len`.

### P032 `find_zero`

- Inputs are coefficient lists of even length whose highest-index coefficient is nonzero. Coefficients are low-degree first.
- Any real zero is acceptable; the grader does not require the same root as a reference implementation.
- The worker independently evaluates the polynomial with the submitted root. A root is accepted when the absolute residual is at most `1e-7 * max(1, scale)`, where `scale` is the coefficient magnitude sum evaluated at `max(1, abs(x))`. The returned value must be a finite value satisfying `numbers.Real` (booleans and strings are rejected).

### P039 `prime_fib`

- Tested values are positive integers `n` from 1 through 10.
- The result is the `n`-th Fibonacci number that is prime, using the standard Fibonacci sequence containing 2, 3, 5, 13, 89, 233, and so on.

### P052 `below_threshold`

- Inputs are integer lists, including empty lists, and an integer threshold.
- "Below" is strict, so an element equal to the threshold makes the result `False`. The empty list is vacuously `True`.

### P063 `fibfib`

- Tested inputs are nonnegative integers from 0 through 100.
- The seeds are `fibfib(0) = 0`, `fibfib(1) = 0`, `fibfib(2) = 1`, followed by the stated three-term recurrence. The inclusion of large indices enforces the statement's requirement for an efficient computation.

### P076 `is_simple_power`

- Inputs are positive integers `x` and `n`.
- The result is `True` exactly when `x == n ** k` for some nonnegative integer `k`; consequently `1` is a power of every tested positive `n`, while `n == 1` reaches only `1`.

### P099 `closest_integer`

- Inputs are strings containing ordinary decimal numbers, including signs and leading/trailing zeros. They are treated as exact decimal representations rather than first rounding through binary float.
- Ties are rounded away from zero. Decimal values strictly below a half go toward zero, and values above a half go away from zero.
- High-precision and large integer strings are included, so an exact-decimal implementation is expected.

### P102 `choose_num`

- Inputs are positive integers `x` and `y`; `x` may be greater than `y`.
- The result is the largest even integer in the closed interval `[x, y]`, or `-1` if the interval is empty or contains no even integer.

### P112 `reverse_delete`

- Inputs are strings; character matching is case-sensitive and all occurrences of every character in `c` are removed.
- The result must be a 2-tuple `(remaining_string, is_palindrome)`, with the boolean checking the remaining string. The empty string counts as a palindrome.

### P123 `get_odd_collatz`

- Tested inputs are positive integers.
- The Collatz sequence includes the starting value and ends at 1. The result is the sorted increasing list of odd values occurring in that sequence; 1 is always present.

### P124 `valid_date`

- The tested form is exactly `mm-dd-yyyy`, using two ASCII decimal digits, a hyphen, two digits, a hyphen, and four digits. Non-ASCII digit strings are outside the test domain.
- Months must be 1 through 12. Days must be 1 through 31 for months 1, 3, 5, 7, 8, 10, and 12; 1 through 30 for months 4, 6, 9, and 11; and 1 through 29 for month 2.
- The statement gives no leap-year rule, so `02-29` is accepted even for a non-leap year such as 2021.

### P126 `is_sorted`

- Inputs are lists of nonnegative integers, including empty and singleton lists.
- A list is sorted when it is nondecreasing. Each distinct value may occur at most twice; a third occurrence makes the result `False`. Empty and singleton lists are `True`.

### P127 `intersection`

- Inputs are closed integer intervals `(start, end)` with `start <= end`, including negative endpoints.
- The intersection length is `min(end1, end2) - max(start1, start2)`; this is the same length convention used by the examples. A missing intersection, a point intersection, and a length of 1 are all non-prime and return `"NO"`.
- The function returns the exact strings `"YES"` or `"NO"`.

### P128 `prod_signs`

- Inputs are integer lists, including empty lists, zeros, and negative values.
- The magnitude is the sum of absolute values. The sign product is 0 if any element is zero, otherwise 1 or -1 according to the parity of negative values. The empty list returns `None`.

### P135 `can_arrange`

- Inputs are integer lists with no duplicate values, including empty and singleton lists.
- Indices are zero-based. The result is the largest index `i > 0` for which `arr[i] < arr[i-1]`, or `-1` when no such index exists.
