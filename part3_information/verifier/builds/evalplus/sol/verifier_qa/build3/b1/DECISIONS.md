# Grading decisions

## Execution and comparison

Each submission is run exactly as supplied in a fresh `sys.executable` subprocess, with no added imports, helper functions, or code extraction. It must bind a callable to the required module-level name; the last binding wins. The globals use `__name__ = "submission"`, so a guarded `if __name__ == "__main__":` block does not run. Ordinary top-level code does run. Inputs are passed as ordinary Python values, and only return values are checked; input mutation is allowed. Prints are discarded. Syntax errors, exceptions, missing functions, and timeouts fail.

Top-level execution and every individual test call have a four-second wall-clock alarm, with no retry. The outer subprocess has a 30-second emergency limit to keep a `verify` call bounded if a submission evades the inner alarm. The verifier runs in a temporary directory and uses Python isolated mode. Cases are deterministic, so repeated calls with the same code normally give the same verdict. No extra memory or process limit is imposed; Python recursion errors fail like other exceptions.

Scalar answers use ordinary Python `==` (including value-equal `int`, `bool`, `float`, Decimal, Fraction, and numpy scalars). Lists and tuples must have the exact expected container type, recursively; a generator is not a list. `None` must be exactly `None`. `P002` and `P032` use the special numeric checks below. These cases sample the valid input domains; they cannot prove correctness for every possible input.

## Per-task inputs and expected results

| Task | Decisions and coverage |
| --- | --- |
| P000 `has_close_elements` | Float lists of 0–40 elements and positive float thresholds. Any distinct pair counts only when `abs(a - b) < threshold`, using ordinary float subtraction. Empty and singleton lists return `False`; exact and rounding-sensitive boundaries are tested. |
| P002 `truncate_number` | Positive floats, including integer-valued floats, values around 2.9 billion, and tiny exponent-format floats down to about `1e-323`. Expected `number - int(number)` with absolute error at most `1e-6`. |
| P006 `parse_nested_parens` | Balanced groups separated by single spaces, plus the empty string. Return a list of maximum depths, or `[]` for empty input. Groups include concatenated balanced sections and nesting up to about 13. |
| P009 `rolling_max` | Integer lists, including empty, negative, repeated, and length up to 40. Return a list of prefix maxima. |
| P022 `filter_integers` | Lists mixing integers, bools, floats, strings, `None`, lists, and dicts. Keep only elements with `type(x) is int`, in order. Nested integers are not extracted. |
| P023 `strlen` | Strings up to 300 code points, including accented text, CJK, emoji, combining marks, control characters, and empty strings. Expected Python `len`, in code points. |
| P032 `find_zero` | Integer coefficients in even-length lists of 2–20, including large coefficients, trailing zero coefficients, multiple roots, and all-zero polynomials. Any finite real number passes if `abs(poly(xs, x)) <= 1e-4`; `poly` is evaluated with the stub's `sum(coeff * math.pow(x, i) ...)`. No `poly` helper is injected into the submission. |
| P039 `prime_fib` | `n = 1` through `12`; the twelfth result is `99194853094755497`. The time limit requires efficient primality testing at the high end. |
| P052 `below_threshold` | Integer lists and thresholds, including negatives, equality, and empty lists. Return true exactly when every element is strictly less than `t`; empty lists return true. |
| P063 `fibfib` | `n = 0` through selected values up to 102. Base values are 0, 0, 1; later terms sum the preceding three. Recursive exponential implementations exceed the time limit. |
| P076 `is_simple_power` | Integer `x` and `n`, including zero, negatives, and values up to about `2**72`. A nonnegative integer exponent must make `n**k == x`; exponent zero makes `x == 1` true for every base, including zero. Exact integer arithmetic is needed on large cases. |
| P099 `closest_integer` | Numeric strings accepted by `float`, including leading zeros, leading/trailing dots, trailing zeroes, `-0`, halves, and very long integers. Convert with `float()` first, then round to nearest integer with ties away from zero. This intentionally follows float rounding even beyond `2**53`. Leading `+`, exponent notation, and whitespace are not tested. |
| P102 `choose_num` | Positive integer bounds up to about 1,000,001, including `x > y`. Return the largest even integer in inclusive `[x, y]`, or `-1`. |
| P112 `reverse_delete` | Delete from `s` every character appearing in `c`, preserving order and case. Return exactly a tuple `(remaining_string, remaining_string_is_palindrome)`. Empty strings are included. |
| P123 `get_odd_collatz` | Positive integers, including 1 and values around `1e34`. Follow Collatz through the first 1, collect odd terms, and return them as a sorted list. |
| P124 `valid_date` | Strings must be exactly ASCII `mm-dd-yyyy`, length 10, with no surrounding whitespace. Month and day ranges use 31, 30, or 29 for February; February 29 is valid in every year. The four-digit year has no numeric range restriction. |
| P126 `is_sorted` | Lists of nonnegative integers up to length 40. Order must be nondecreasing. A value may appear twice, but any three consecutive equal values fail. Empty and singleton lists pass. |
| P127 `intersection` | Closed intervals passed as two-element **lists** of integers, each with start at most end. Intersection length is `min(end) - max(start)` (no `+1`). Return `"YES"` only when that length is prime; disjoint and point intersections return `"NO"`. Lengths reach about 1.1 billion. |
| P128 `prod_signs` | Integer arrays, including empty, zeros, and mixed signs. Empty must return exactly `None`; otherwise multiply the sum of absolute values by the product of signs. |
| P135 `can_arrange` | Distinct-integer arrays, including empty and singleton, up to length 40. Return the largest zero-based index `i` with `arr[i] < arr[i-1]`, or `-1`. |
