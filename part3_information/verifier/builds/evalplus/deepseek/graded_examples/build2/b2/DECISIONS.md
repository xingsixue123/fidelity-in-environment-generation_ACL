# Grader decisions

## Execution model

- `verify` recognizes only the 20 task ids listed in the README. Any other id, a non-string argument, a missing or non-callable function, a syntax/load error, an exception, a wrong result, or a timeout returns `FAIL`.
- The submission source is written to a temporary file and executed by `sys.executable` in a fresh subprocess. The source is never compiled or executed in the grader process.
- The child starts in a temporary working directory with stdin, stdout, and stderr redirected to `/dev/null`, so prints cannot interfere with grading. The parent accepts a run only when the child exits normally and writes the private completion marker.
- Alarm-based timeouts of 4 seconds cover loading and each individual call/comparison. A 20-second outer limit also kills the child's process group if a submission overrides or evades the alarm. This keeps one `verify` call below roughly 30 seconds.
- Results are compared with Python equality (`result == expected`). Thus numerically equal scalar values such as `2` and `2.0` are accepted, while ordered containers must have the expected structure (for example, a list is not equal to a tuple). All cases are deterministic and fixed.

## Per-task input and comparison decisions

- **P015 `string_sequence`**: non-negative integer `n`. Exact string with single spaces, from 0 through `n` inclusive. Tests cover `n = 0, 1, 3, 5, 10, 50`.
- **P019 `sort_numbers`**: space-delimited number words from `zero` through `nine`; duplicates are valid, and the empty string maps to the empty string. Output must use one space between words.
- **P028 `concatenate`**: any list of strings, including the empty list and empty-string elements. Comparison is exact string equality.
- **P035 `max_element`**: non-empty numeric lists. Tests include duplicates, all-negative lists, zero, floats, and a long list that exposes exponential recursive implementations.
- **P043 `pairs_sum_to_zero`**: integer lists are the stated domain; the two elements must be at distinct indices, so `[0, 0]` is `True` and `[0]` is `False`. Because the supplied reference example explicitly requires it, the empty string is also tested and expected to return `False` rather than raise. Empty lists and one-element lists are `False`.
- **P047 `median`**: non-empty numeric lists. Even-length medians are the average of the two middle values. The docstring's value `15.0` for `[-10, 4, 6, 1000, 10, 20]` is arithmetically inconsistent; the grader uses the actual median, `8.0`, as the reference example does.
- **P053 `add`**: integer arguments, including negatives and large integers. Exact arithmetic equality is required.
- **P055 `fib`**: non-negative integer `n`, with `fib(0) = 0`. Tests include small values, `10`, `30`, `63`, and `100`; exact integer comparison is used.
- **P064 `vowels_count`**: arbitrary strings, including the empty string. Matching is case-insensitive for `a, e, i, o, u`; `y` counts only when it is the final character. For example, `why` is `1` but `yellow` is `2`.
- **P075 `is_multiply_prime`**: integers below 100, including negatives and zero. A number is `True` only when its prime factorization (with multiplicity) has exactly three factors, so `8 = 2*2*2` and `12 = 2*2*3` are true while `-98`, `0`, `1`, primes, and numbers with a different factor count are false. The upper boundary 100 is not tested because the statement restricts inputs to less than 100.
- **P077 `iscube`**: arbitrary Python integers, positive, negative, zero, and very large. Binary-search-friendly huge perfect cubes and near-cubes are included. Exact `True`/`False` is required; loop-until-the-cube implementations time out on the huge cases.
- **P095 `check_dict_case`**: dictionaries may have arbitrary keys, but every key must be a string and all keys must be lower-case or all upper-case. Case tests use Python `str.islower`/`str.isupper` semantics, so strings without a cased character (for example `"5"`, `"12345"`, or the empty key) are neither. Empty dictionaries return `False`.
- **P107 `even_odd_palindrome`**: `1 <= n <= 1000`. The result is `(even_count, odd_count)` for palindromic integers in `1..n`, classifying by the integer's parity, not by digit count. Endpoint `n = 1000` is included.
- **P111 `histogram`**: space-separated lower-case letters. Only letters tied for the maximum frequency are returned; the empty string gives `{}`. Dictionary equality is order-insensitive.
- **P116 `sort_array`**: any integers. The reference examples include negatives despite the non-negative wording, and their result corresponds to sorting by `(bin(x).count("1"), x)`. The resulting key gives `[1, 2, 4, 3, 5]` for `[1, 5, 2, 3, 4]` and `[-4, -2, -6, -5, -3]` for `[-2, -3, -4, -5, -6]`.
- **P121 `solution`**: non-empty integer lists. Positions are zero-based, so indices 0, 2, ... are even. Sum the odd-valued elements at those positions; negative odd values contribute their signed value.
- **P125 `split_words`**: whitespace has priority and is collapsed by whitespace splitting. If there is no whitespace but a comma exists, split on commas and retain empty fields. Otherwise return the count of ASCII lower-case letters whose zero-based alphabet index is odd (`b, d, f, ...`). The empty string returns `0`.
- **P131 `digits`**: positive integers. Multiply all odd decimal digits; return `0` when there is no odd digit. Includes zeros among the digits and repeated odd digits.
- **P132 `is_nested`**: strings containing only square brackets. `True` means the string contains a contiguous, valid balanced bracket sequence of depth at least two. This matches all supplied examples, including `[[]][[ -> True` (unmatched trailing text outside the nested sequence is allowed) and `[][][] -> False` (the example establishes that characters from separate pairs may not be stitched together). Empty and incomplete strings are false.
- **P160 `do_algebra`**: valid operator/operand pairs from the statement (non-negative operands, one more operand than operator, at least one operator). The expression follows Python precedence and associativity, including `**` before `*//`, left-associative `-` and `//`, and right-associative `**`. Tests avoid division by zero. Comparisons are exact, though Python's numeric equality is used.
