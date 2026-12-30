# Grader decisions

## Global behavior

- `verify` is defensive: an unknown task id, a non-string argument, malformed subprocess output, a crash, or an internal grader error returns `FAIL`. It does not raise.
- Every test input runs in a fresh untrusted Python subprocess (`sys.executable -I`). A submission's source is compiled and executed exactly as submitted; markdown/prose is not extracted and imports are not inserted.
- Each input has a 4-second wall-clock limit, with no retry. The complete `verify` call also has a 29-second global deadline. On timeout the child process group is killed and the submission fails.
- Child processes have conservative CPU, address-space, and file-size resource limits. Output and stderr are discarded so ordinary prints cannot block grading.
- Top-level code runs with `__name__ == "__main__"`. Thus leftover self-tests, `input()`, or `sys.exit()` in that block affect grading. A RecursionError or any other raised exception fails.
- The grader calls the object bound to the required function name after execution. Any callable binding is accepted, and the final binding wins. Body-only snippets that do not define the name fail.
- Scalar results use Python `==`, so value-equal scalars of other types pass (`15.0`, `True == 1`, and NumPy scalar types). Containers are checked with exact tuple/list/dict types recursively. Generators and other sequence types fail. In-place mutation is not checked.
- Inputs are passed as Python values, including lists rather than tuples where applicable. A NumPy array where the signature requires a list is treated as a different container type and fails.

## Task-specific rules

- **P000 `has_close_elements`**: ordinary float subtraction and strict `abs(a-b) < threshold`. Empty and singleton lists return `False`; exact-boundary and float-rounding cases are tested.
- **P002 `truncate_number`**: return value must be numeric and within absolute tolerance `1e-6` of `number - int(number)`. Tiny and integer-valued positive floats are tested.
- **P006 `parse_nested_parens`**: the empty string must return exactly `[]`; otherwise each space-separated balanced group's maximum depth is required as a list.
- **P009 `rolling_max`**: the running maximum is required as a list. Empty input returns an empty list.
- **P022 `filter_integers`**: only elements with `type(value) is int` are kept. Bool, integer-valued float, NumPy integer, and nested integer cases are rejected.
- **P023 `strlen`**: expected to be Python `len` in code points, including non-ASCII strings. `strlen = len` passes.
- **P032 `find_zero`**: the result must be a finite real number and satisfy the stub's polynomial residual `abs(poly(xs, x)) <= 1e-4`. Any real root passes. The stub's `poly` is not supplied to the submission. Cases include ill-conditioned coefficients, trailing zeros, and all-zero coefficient lists.
- **P039 `prime_fib`**: tested through `n=12`. A fast primality test is needed for the 17-digit result.
- **P052 `below_threshold`**: strict `<`; equal elements are not below and empty lists return `True`.
- **P063 `fibfib`**: tested from `n=0` through `n=102`, requiring an iterative or memoized solution rather than exponential recursion.
- **P076 `is_simple_power`**: exact integer arithmetic is required. The edge cases from the task notes include zero, negative bases, `n=0`, and values beyond `2**53`.
- **P099 `closest_integer`**: convert with `float()`, choose the nearest integer, and round exact `.5` values away from zero. This intentionally follows float conversion for very large digit strings. Forms tested include trailing zeros, leading zeros, a trailing dot, a leading dot, and `-0`.
- **P102 `choose_num`**: positive integer ranges, reversed ranges, and ranges around one million are tested.
- **P112 `reverse_delete`**: the result must be exactly a tuple `(remaining_string, palindrome_bool)`, not a list.
- **P123 `get_odd_collatz`**: the sorted odd values are required. Large `n` values exercise long integer arithmetic; natural recursion below the default depth is acceptable.
- **P124 `valid_date`**: strict `mm-dd-yyyy`: length 10, hyphens at positions 2 and 5 (0-based), all digit fields, a 2-digit month/day, and a 4-digit year. No surrounding whitespace is allowed. Feb. 29 is valid in every year and the year value is not otherwise checked.
- **P126 `is_sorted`**: ascending order with no value occurring more than twice.
- **P127 `intersection`**: intervals are two-element lists. Intersection length is `min(end1, end2)-max(start1, start2)` when positive, otherwise zero; primality is judged on that length. Efficient sqrt/Miller-Rabin primality testing is needed for large cases.
- **P128 `prod_signs`**: an empty list must return exactly `None`; otherwise the signed magnitude sum is required.
- **P135 `can_arrange`**: the largest descent index `i` where `arr[i] < arr[i-1]`, or `-1`.
