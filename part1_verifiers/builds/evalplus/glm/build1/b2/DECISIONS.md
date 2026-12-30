# Grader decisions

## General policy

- `verify` never lets an exception escape and runs every submission in a separate Python subprocess using `sys.executable -I`.
- A call is allowed up to 20 seconds overall. Each function call also has a 1-second signal-based limit inside the worker. The worker process is killed by process group on timeout.
- The grader compares the returned object with Python equality. Boolean answers must be actual `bool` values, not `0`/`1`. Tuple/list distinctions and other container distinctions follow Python equality.
- Extra functions, imports, printing, and non-fatal stdout/stderr are allowed. Missing functions, syntax/import errors, exceptions, wrong returns, and timeouts fail.
- The deterministic hidden cases are stored in `tests.py` and are deliberately broader than the visible docstring examples.

## Per-task decisions

- **P015**: Test nonnegative integers, including `n=0`; output is one space-delimited inclusive sequence.
- **P019**: Input words are exactly the ten lowercase number words. Empty input returns an empty string. Sort by the corresponding numeric value.
- **P028**: Concatenate every list element in order; the empty list returns `""`.
- **P035**: Test nonempty integer lists. Return the maximum value.
- **P043**: “Distinct elements” means two different positions, so `[0, 0]` is `True`. Empty lists return `False`.
- **P047**: Test nonempty integer lists. Even-length medians are the average of the two middle values; numeric equality is accepted for odd-length results.
- **P053**: Test positive, negative, zero, and large integer additions.
- **P055**: Use the standard Fibonacci interpretation with `fib(0) == 0` and `fib(1) == 1`.
- **P064**: Count `a/e/i/o/u` case-insensitively. `y/Y` counts only when it is the final character.
- **P075**: For `1 <= a < 100`, require exactly three prime factors counting multiplicity. Thus `8=2*2*2` is valid.
- **P077**: Test positive, negative, zero, and non-cube integers. Cubes are checked exactly.
- **P095**: Use Python `str.islower()` and `str.isupper()` for string keys. Any non-string key or an empty dictionary fails.
- **P107**: Count palindromes from `1` through `n` inclusive and return `(even_count, odd_count)`.
- **P111**: Tokens are lowercase letters separated by single spaces. Return every letter attaining the maximum count; empty input returns `{}`.
- **P116**: Follow the non-negative-integer rule in the statement. Sort by `(number of 1 bits, numeric value)`.
- **P121**: Use zero-based positions: sum odd-valued elements at even indices.
- **P125**: Whitespace takes priority over commas. Whitespace splitting uses Python whitespace semantics and does not create empty tokens. Otherwise split commas, or return the count of lowercase letters at odd zero-based alphabet positions.
- **P131**: Treat `n` as positive and use its decimal digits. Return `0` only when every digit is even.
- **P132**: Return `True` exactly when a subsequence with pattern `[ [ ] ]` exists, which is equivalent to a valid subsequence containing nesting.
- **P160**: Use normal infix precedence and Python semantics for the five listed operators, including right-associative `**`. Test cases avoid division by zero and unreasonably large exponentials.
