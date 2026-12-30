# Hidden grader decisions

## Execution and safety

- Every submission is copied into a fresh temporary directory and imported only in a fresh `python -I` subprocess.
- The subprocess gets an 8-second wall timeout, 6-second CPU limit, 512 MiB address-space limit, and a 2 MiB output/file-size limit. It runs in its own process group and is killed if necessary.
- Submission stdout/stderr are captured and ignored; the runner writes only a small JSON result. Unknown task IDs, malformed source, missing functions, non-JSON-serializable results, errors, timeouts, and internal grader exceptions all produce `FAIL`; `verify` itself never raises.
- Tests are embedded in `verifier.py`. Expected values are computed with independent deterministic oracle logic in the grader, not by executing submitted code.

## Comparison rules

- Results are compared by value. Booleans must be actual booleans for P043, P095, and P132. P107 must return a tuple.
- For even-length P047 inputs, the result is compared numerically, so an equivalent integer-valued float such as `8.0` is accepted.
- P095 uses JSON-serializable string-key cases plus hardcoded non-string-key cases, including `8` and `None`.

## Task-specific input decisions

- P015: nonnegative integer `n`, tested over `0..40`.
- P019: only valid words `zero` through `nine`, including empty and whitespace-separated inputs.
- P028/P035/P043/P047/P053/P055/P121/P131: ordinary integer/list inputs implied by the statements; no validation for invalid types or out-of-domain values is required.
- P064: case-insensitive vowels; terminal `y` or `Y` counts, while interior `y` does not.
- P075: positive integers `1 <= a < 100`; repeated prime factors count, so `8` and `12` return true.
- P077: integer inputs; exact integer cube membership is checked without requiring any particular range.
- P107: positive integers through `1000`.
- P111: inputs contain space-separated lowercase words or are empty; all maximum-count words are returned.
- P116: the supplied examples show negative values despite the prose saying non-negative. To match the reference, binary one counts use Python's `str(bin(value))`; values with equal one counts are ordered by value.
- P125: whitespace is checked first, then commas, then lowercase odd-order letters. A string containing whitespace is split even if it also contains commas.
- P132: inputs contain only `[` and `]`. To resolve ambiguity around subsequence versus substring and to match the supplied reference, only a balanced substring beginning at some `[` must reach nesting depth two or more.
- P160: nonnegative operands and the five listed operators. Exponents are kept small; generated floor-division denominators avoid zero division. Python precedence and left-associative `+ - * //` and right-associative `**` are used.

## Known statement/reference discrepancies

- P047's second doctest says `15.0`, but the standard median of `[-10, 4, 6, 1000, 10, 20]` is `8.0`, which the supplied reference also returns. The grader uses the standard median definition.
- P116's prose says nonnegative integers while its examples include negative integers. The grader follows the supplied reference behavior for both.
- P132's wording says subsequence, but its examples and supplied reference implement the substring-based rule above. The grader follows the supplied reference.
