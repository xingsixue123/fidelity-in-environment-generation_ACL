# Grader decisions

## Interface and execution

- `verify(task_id, code)` accepts exactly the 20 task ids in the batch. Any unknown task id, non-string input, missing function, syntax error, import error, exception, timeout, or malformed result returns `FAIL`.
- The submitted source is compiled and executed exactly as received. Markdown fences, prose, body-only fragments, and files that rely on imports or helper definitions not present in the submission are not repaired.
- No `typing` imports, `poly`, or other helpers are injected. The submitted program must create the required name itself.
- The program is executed in a fresh `sys.executable` subprocess, in a temporary working directory, with stdin connected to `/dev/null` and stdout/stderr discarded. The grader process never executes submitted code.
- The submission namespace uses `__name__ == "__main__"`. Top-level code and any `if __name__ == "__main__":` block therefore run during module initialization. Leftover self-tests are harmless if they print or pass, but an interactive `input()`, an assertion failure, or an infinite loop there can fail the submission.
- After initialization, the function bound to the required name is called. The last binding wins, and a callable alias such as `strlen = len` is accepted.
- Every function call has a 4 s wall-clock limit. Reference calls are only milliseconds, so this is the `max(4 s, 4 x reference time)` limit in practice. Module initialization and the `__main__` block also have a 4 s limit. There are no retries.
- A 25 s process-level watchdog is a safety fallback for code that defeats the per-call timer. It is not intended as a normal whole-submission budget. A 21 s CPU limit, 1.5 GiB address-space limit, and 8 MiB file-size limit are also applied. `RecursionError` and `MemoryError` are ordinary failures.
- Tests are deterministic. Random-looking cases use fixed seeds. A submission is run once; nondeterministic submissions are not retried.
- Inputs are passed to the child without the expected outputs. Expected results are compared only in the grader process.

## Result comparison

- Ordinary scalar answers are compared with Python `==`. Thus `15.0` matches `15`, `1`/`0` match `True`/`False`, and a NumPy scalar matches an equal Python scalar.
- Lists and tuples must have exactly the expected built-in container type, recursively. A tuple is not accepted for a list result and a list is not accepted for a tuple result. List/tuple subclasses and NumPy arrays fail container checks.
- `None` must be exactly `None`; in particular, `prod_signs([])` may not return `0`.
- `truncate_number` is compared numerically with absolute tolerance `1e-6`; the result must be finite.
- `find_zero` is judged only by the residual `abs(poly(xs, x)) <= 1e-4`, where `poly` is the stub's coefficient-times-`math.pow` formula. For an all-zero coefficient list, any finite real result passes.
- Scalars not representable by the child's safe result encoder (for example an arbitrary custom object) fail rather than being evaluated with arbitrary code in the grader process.

## Per-task choices

- **P000 `has_close_elements`**: compare ordinary float subtraction with `abs(a - b) < threshold`. Empty and single-element lists return `False`; exact-threshold pairs do not count. Cases include the specified float-rounding examples.
- **P002 `truncate_number`**: expected value is `number - int(number)` for positive floats. Tests include integer-valued inputs, large values near `2.9e9`, and exponent-notation tiny values down to `1e-323`.
- **P006 `parse_nested_parens`**: groups split on single spaces, maximum nesting depth is returned per group, and the empty string returns `[]`. No leading/trailing/repeated-space or unbalanced cases are used.
- **P009 `rolling_max`**: returns the cumulative maximum as a list. Empty input returns `[]`; negative values, duplicates, and unsorted inputs are tested.
- **P022 `filter_integers`**: keeps only elements whose exact type is `int`. Booleans, integer-valued floats, `None`, strings, containers, and all nested values are discarded.
- **P023 `strlen`**: Python `len` in Unicode code points. Empty, accented, combining, emoji, NUL-containing, and long strings are tested.
- **P032 `find_zero`**: coefficient lists have 2 to 20 integer entries, including trailing zero coefficients, large coefficients up to about `1.9e9`, multiple real roots, leading zero coefficients, and all-zero lists. Any finite root of the stated polynomial passes.
- **P039 `prime_fib`**: all `n = 1..12` are tested, including `prime_fib(12) == 99194853094755497`. A fast primality test is needed within the 4 s limit.
- **P052 `below_threshold`**: an element equal to the threshold is not below it. Empty lists return `True`, including for thresholds `5`, `0`, and `-1`.
- **P063 `fibfib`**: tests include `n = 0`, `n = 1`, and `n = 102`. Linear or memoized solutions are fast enough; unmemoized exponential recursion times out.
- **P076 `is_simple_power`**: exact integer arithmetic is expected. Tests include the specified zero/negative cases, `(125, 5)`, and integers beyond `2**53` up to about `4.7e21`.
- **P099 `closest_integer`**: the string is converted with `float()` and rounded to nearest, with exact ties away from zero. Tests include trailing/leading zeros, trailing/leading dots, `-0`, exact half cases, and values beyond `2**53`, including the required float-derived answer for `39456789009000000001`.
- **P102 `choose_num`**: both arguments are positive integers. The result is the largest even integer in the closed interval, or `-1` when `x > y` or no even integer exists.
- **P112 `reverse_delete`**: returns exactly a 2-tuple `(remaining_string, is_palindrome)`. Empty strings, all characters removed, repeated characters, Unicode, and non-palindromes are tested.
- **P123 `get_odd_collatz`**: returns a sorted list of the distinct odd values in the Collatz trajectory ending at `1`. Inputs include `n = 1`, large record-like values, and `10**34 - 1` (the roughly 961-step case called out by the task owner).
- **P124 `valid_date`**: requires exactly length 10, hyphens at positions 2 and 5, two ASCII digits for month and day, four ASCII digits for year, month `1..12`, and the appropriate 31/30/29 day limit. February 29 is accepted regardless of year, and year value is not otherwise checked. Whitespace, shorthand components, wrong separators, and non-ASCII digits fail.
- **P126 `is_sorted`**: the list must be nondecreasing and no value may occur more than twice. Empty and singleton lists are sorted; examples with one or two copies and with three copies are included.
- **P127 `intersection`**: both intervals are passed as 2-element lists. Closed-interval overlap length is `min(rights) - max(lefts)`; a nonpositive length returns `"NO"`. Intersection lengths around `1.1e9`, including large primes, are tested, so trial division up to the value times out while `sqrt(n)` primality testing passes.
- **P128 `prod_signs`**: the result is `sum(abs(x)) * product(sign(x))`, with any zero making the result zero. Empty input must return exactly `None`.
- **P135 `can_arrange`**: returns the largest zero-based index `i` with `arr[i] < arr[i-1]`, or `-1`. Empty and singleton inputs return `-1`; multiple inversions distinguish the last index from the first.
