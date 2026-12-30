# Hidden Grader Design Decisions

## Architecture

- **Subprocess isolation:** Every submission runs in a fresh `subprocess.run([sys.executable, "runner.py"])` with a 25-second wall-clock timeout. No `exec()` in the grader process. The runner reads a JSON payload from stdin and writes a JSON result to stdout.
- **Two execution modes:**
  - **Function-call mode:** For most tasks, the verifier loads the task's own module (from `tasks/`) and calls the target function with prepared arguments. The runner only receives the task ID, function name, and argument list.
  - **Source-evaluation mode:** For `P032` (`find_zero`), the full submission source is sent to the runner, which `exec()`s it and then evaluates expression strings (e.g. `round(find_zero(...), 6)`). This is used because the reference `find_zero` mutates its input list via `xs.reverse()` and `xs.pop()`.
- **Result serialization:** The runner converts return values to JSON-serializable form. Tuples, sets, and frozensets are converted to lists; dicts become list-of-pairs. This avoids ordering issues with sets while still allowing comparison.
- **Result comparison:** The verifier normalizes both actual and expected values through a recursive type-tagging step (`_json_revisions`) so that `[1, 2]` and `(1, 2)` are not confused, but `(1, 2)` and `(1, 2)` match. Then it compares JSON dumps. If JSON serialization fails, it falls back to `repr()` comparison.
- **Float tolerance:** For `P002` (`truncate_number`), a relative tolerance of `1e-6` is allowed because floating-point decimal extraction can produce tiny errors (e.g. `0.45600000000000307` for `123.456`).
- **P032 grading:** The reference solution's `find_zero` uses an unconventional Horner-like method that does not always produce a true root of the polynomial. The grader uses three test cases where the reference does produce a genuine zero (`poly(x) == 0`): `[−2,−3,0,1]`, `[−2,−5,−1,2]`, and `[−4,−20,−15,−3]`. Expected outputs are `2.0`, `2.0`, and `−2.0` respectively (after `round(..., 6)`), with a tolerance of `2e-3`. Any submission that produces these same values passes.

## Input Domain per Task

| Task | Function | Input assumptions | Output comparison |
|------|----------|-------------------|-------------------|
| P000 | `has_close_elements(numbers, threshold)` | `numbers` is a list of floats; `threshold` is a float. Covers empty, exact threshold boundary, close pairs, and far pairs. | Exact boolean. |
| P002 | `truncate_number(number)` | `number` is a positive float. Covers whole numbers and fractional values. | Relative tolerance `1e-6`. |
| P006 | `parse_nested_parens(s)` | `s` is a string of space-separated paren groups. Covers single, nested, empty, and whitespace-only input. | Exact list of ints. |
| P009 | `rolling_max(numbers)` | `numbers` is a list of ints. Covers empty, increasing, decreasing, and mixed. | Exact list of ints. |
| P022 | `filter_integers(values)` | `values` is a list of any Python objects. Uses `type(x) == int` semantics (so `True`/`False` are excluded). | Exact list. |
| P023 | `strlen(string)` | `string` is a str. Covers empty, ASCII, spaces, and Unicode. | Exact int. |
| P032 | `find_zero(xs)` | `xs` is a list of floats with even length. Uses the three cases listed above where the reference algorithm produces a genuine zero. | Numeric comparison with tolerance `2e-3`. |
| P039 | `prime_fib(n)` | `n` is a positive integer (1–6 tested). Sequence: 2, 3, 5, 13, 89, 233. | Exact int. |
| P052 | `below_threshold(l, t)` | `l` is a list of ints; `t` is an int. Covers empty, equal-to-threshold, and negative values. | Exact boolean. |
| P063 | `fibfib(n)` | `n` is a non-negative int (0–12 tested). Recurrence: `fibfib(n) = fibfib(n-1) + fibfib(n-2) + fibfib(n-3)`. | Exact int. |
| P076 | `is_simple_power(x, n)` | `x` and `n` are ints. Covers 1, 0, base 1, and standard powers. | Exact boolean. |
| P099 | `closest_integer(value)` | `value` is a string representing a number. Covers positive, negative, whole, and half-way cases. `round()` uses banker's rounding, so the implementation must handle ties away from zero. | Exact int. |
| P102 | `choose_num(x, y)` | `x` and `y` are positive ints. Covers reversed range, no even number, and exact even boundaries. | Exact int. |
| P112 | `reverse_delete(s, c)` | `s` and `c` are strings. Covers empty `s`, all characters removed, and palindrome checks. | Exact tuple `(str, bool)`. |
| P123 | `get_odd_collatz(n)` | `n` is a positive integer. Covers `n=1` (trivially `[1]`), small `n`, and `n=27` (long sequence). | Exact sorted list. |
| P124 | `valid_date(date)` | `date` is a string. Uses `mm-dd-yyyy` format. February always allows 29 days (per the spec, no leap-year check). Covers empty, wrong separator, out-of-range, and short year. | Exact boolean. |
| P126 | `is_sorted(lst)` | `lst` is a list of non-negative ints. "Ascending" allows equal adjacent values. Fails if any value appears more than twice. | Exact boolean. |
| P127 | `intersection(a, b)` | Each interval is a `(start, end)` pair of ints. Overlap length is `end - start` (number of integer points in the overlap minus 1). Length must be a positive prime to return `"YES"`. | Exact string. |
| P128 | `prod_signs(arr)` | `arr` is a list of ints. Returns `None` for empty, `0` if any zero is present, otherwise `sign_product * sum_of_absolute_values`. | Exact int or `None`. |
| P135 | `can_arrange(arr)` | `arr` is a list of unique ints. Returns the largest index `i` where `arr[i] < arr[i-1]`, or `-1` if sorted. | Exact int. |

## Security and Robustness

- Submissions are never `exec()`d in the grader process. All execution happens in a subprocess that communicates only via stdin/stdout JSON.
- A 25-second wall-clock timeout is enforced on the subprocess. If the submission hangs, `verify` returns `"FAIL"` via `subprocess.TimeoutExpired`.
- Source length is capped at 500,000 characters.
- Unknown task IDs, non-string code, syntax errors, missing functions, async functions, and runtime exceptions all return `"FAIL"` without raising.
- The `verify()` function has a broad `except Exception` fallback to guarantee it never raises.
