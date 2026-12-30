# Grader decisions

## Runtime and comparison

- Each submission is written to an isolated temporary directory and imported only in a child Python process.
- The child receives stdin from `/dev/null`; its stdout/stderr are discarded so prints cannot affect grading. Results are exchanged through a JSON file.
- A submission has a 10-second wall-clock limit, 9-second CPU limit, 512 MiB address-space limit, and 1 MiB file-size limit. A timeout, crash, syntax error, missing target function, exception, or no result is `FAIL`.
- The parent grader never imports/execs submission code and catches all internal errors as `FAIL`.
- Outputs use equality with return-type checks: booleans, strings, lists, tuples, and dictionaries must have the stated type; numeric `int`/`float` results may be equal across those two numeric types, but a boolean is not accepted where a numeric result is expected. For dictionaries, order does not matter.
- Tests are stored in `tests.py` next to `verifier.py`.

## Per-task semantics

- **P015** — Test nonnegative integers. Return one space-delimited string for `0` through `n`.
- **P019** — Input contains only the ten named numerals. Split on whitespace runs and rejoin sorted words with single spaces; duplicates are allowed.
- **P028** — Test lists of strings, including the empty list and empty string elements.
- **P035** — Test nonempty lists of integers and return the greatest element.
- **P043** — “Distinct elements” means distinct positions. Thus `[0, 0]` returns `True`; empty and one-element lists return `False`.
- **P047** — Test nonempty lists and use the standard median: middle value for odd length, arithmetic mean of the two middle values for even length. The obvious typo in the example (`15.0`) is not followed; the stated task and reference implementation agree with `8.0` for that input.
- **P053** — Test integer operands, including negative and zero values.
- **P055** — Use Fibonacci indexing `fib(0)=0`, `fib(1)=1`, with `n >= 0`. Test through `n=25` so naïve exponential recursion remains feasible but clearly inefficient implementations still have time to finish.
- **P064** — Count `a/e/i/o/u` case-insensitively; count `y/Y` only in the final character position. The empty string has zero vowels.
- **P075** — Test integers from `-2` through `99`; return `True` exactly when the number has three prime factors counted with multiplicity. Repeated factors are allowed (for example, `8`, `27`, and `98`).
- **P077** — Test positive, negative, and zero integers for exact integer-cube status.
- **P095** — Empty dictionaries return `False`. All keys must be strings and either all satisfy `str.islower()` or all satisfy `str.isupper()`; values are irrelevant.
- **P107** — For `1 <= n <= 1000`, count palindromic integers from `1` through `n` and return `(even_count, odd_count)`.
- **P111** — Split on whitespace runs and return every token attaining the maximum count. Empty/whitespace-only input returns `{}`.
- **P116** — Follow the prose rule for nonnegative integers: primary key is popcount, secondary key is numeric value. Hence `[1, 5, 2, 3, 4]` sorts to `[1, 2, 4, 3, 5]`. The contradictory negative-integer examples in the prompt are outside the tested domain.
- **P121** — For a nonempty integer list, sum odd-valued elements at zero-based even indices.
- **P125** — If whitespace is present, use Python `str.split()` semantics. Otherwise, if a comma is present, split on every comma (including empty fields). If neither exists, count lowercase alphabetic characters at odd zero-based alphabet positions.
- **P131** — For a positive integer, multiply its odd decimal digits; return `0` when there are no odd digits.
- **P132** — Follow the written “valid subsequence” rule: return `True` exactly when indices `i < j < k < l` exist with two `[` at `i,j` and two `]` at `k,l`. For example, `"[[][]"` is `True`. Bracket-only strings are tested, including malformed prefixes/suffixes.
- **P160** — Test nonnegative integer operands and the five listed operators. Evaluate using normal infix precedence and standard Python left associativity, except `**`, which is right-associative. Test expressions avoid division by zero and exponentials large enough to hang.
