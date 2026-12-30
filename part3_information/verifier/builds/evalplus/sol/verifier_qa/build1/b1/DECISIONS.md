# Grader decisions

The submitted text is compiled and run as a full Python program in a fresh subprocess with `__name__ == "__main__"`. The final module-level binding of the requested name must be callable. No imports, helpers, or code extraction are supplied; markdown fences, syntax errors, missing names, exceptions, and `input()` calls that cannot read input fail. Candidate output is discarded. Each call gets a 4 second wall-clock limit, with no retry and no separate whole-submission budget. A subprocess is killed with its process group on failure or completion. It runs with isolated Python startup, an empty temporary working directory, no stdin, a 4 GiB address-space limit, and a 16 MiB file-size limit. Numerical library thread counts are set to one. Tests are deterministic; submissions run once. A recursive solution that raises `RecursionError` fails. Input mutation is allowed because only returned values are checked.

Scalar answers use ordinary Python equality, allowing value-equal types such as `15.0` for `15` or `1` for `True`. Expected `list` and `tuple` results require those exact outer types; `None` requires exactly `None`. A comparison exception fails.

| Task | Input and output decisions |
| --- | --- |
| P000 `has_close_elements` | Finite float lists, including empty and singleton lists, and positive thresholds. Test every pair using ordinary float subtraction and strict `<`; exact boundaries do not count. Rounding-sensitive pairs are included. |
| P002 `truncate_number` | Positive floats, including integral floats and tiny exponent-notation values. Expected result is `number - int(number)` with absolute tolerance `1e-6`. |
| P006 `parse_nested_parens` | Balanced parenthesis groups separated by single spaces, plus the empty string. Return the maximum nesting depth for each group as a list; empty input returns `[]`. |
| P009 `rolling_max` | Integer lists, including empty, negative, repeated, and 40-element lists. Return the prefix maxima as a list. |
| P022 `filter_integers` | Mixed Python lists. Keep elements only when `type(element) is int`, so booleans and integer-valued floats are removed; nested lists are not flattened. Return a list. |
| P023 `strlen` | Strings up to 300 Python characters, including non-ASCII text and combining characters. Length uses Python `len`, in code points. |
| P032 `find_zero` | Even-length integer coefficient lists of length 2–20, including zero leading coefficients, all-zero polynomials, large coefficients, and polynomials with several real roots. A finite real return value passes when the stub's `sum(coeff * math.pow(x, i) ...)` has absolute residual at most `1e-4`. Any real root passes; no `poly` helper is injected. |
| P039 `prime_fib` | Positive ordinal `n` from 1 through 12. The 12th answer is `99194853094755497`; fast primality checking is needed. |
| P052 `below_threshold` | Integer lists and integer thresholds, including empty lists and negative thresholds. Empty returns `True`; every element must be strictly below `t`. |
| P063 `fibfib` | Nonnegative `n`, including 0, 1, and up to 102. Sequence starts `0, 0, 1` and then sums the preceding three terms. |
| P076 `is_simple_power` | Integer `x` and `n`, including zero, negatives, and exact powers around `4.7e21`. An exponent is a nonnegative integer, so `x == 1` always passes and `(0, 0)` is true. Tests use exact integer powers. |
| P099 `closest_integer` | Strings accepted by `float`, including leading zeros, a leading or trailing decimal point, trailing zeros, negative zero, and very large digit strings. Expected answer uses `float(value)` and rounds nearest with halfway ties away from zero. Exact-decimal answers can differ on values beyond `2**53`. |
| P102 `choose_num` | Positive integer endpoints up to about 1,000,001, including `x > y`. Return the largest even integer in the inclusive range or `-1`. |
| P112 `reverse_delete` | Strings, including empty strings, Unicode, and cases where all characters are deleted. Remove all characters occurring in `c`, then return exactly a tuple `(remaining, remaining == remaining[::-1])`. |
| P123 `get_odd_collatz` | Positive integers, including 1 and values near `1e34`. Include the starting value and terminal 1 when odd, deduplicate odd terms, and return them sorted in a list. |
| P124 `valid_date` | Date strings require exactly ASCII `mm-dd-yyyy`: length 10, hyphens in positions 3 and 6, and digit fields of lengths 2, 2, and 4. Months are 1–12, days are 1–31/30/29 by month, February 29 is valid in every year, and the year value is unrestricted. Whitespace and short fields fail. |
| P126 `is_sorted` | Nonnegative integer lists, including empty lists. Ascending means nondecreasing, with at most two occurrences of each value. |
| P127 `intersection` | Intervals are passed as two-element lists of integers, with valid ordered endpoints. The intersection length is `min(endpoints) - max(starts)`, without adding one for closed endpoints. Return exactly `"YES"` if that length is prime, otherwise `"NO"`. Lengths reach 1.1 billion. |
| P128 `prod_signs` | Integer lists. Empty returns exactly `None`; otherwise return `sum(abs(x))` times the product of signs, with any zero yielding zero. |
| P135 `can_arrange` | Lists of distinct integers. Return the greatest index `i` with `arr[i] < arr[i-1]`, or `-1` if none. |
