# Grader decisions

## Runtime and comparison

- `verify(task_id, code)` runs one submission in one isolated Python subprocess with a 10-second timeout and returns only `"PASS"` or `"FAIL"`. Any missing function, syntax/runtime error, timeout, wrong result, or wrong output type is `"FAIL"`.
- Test cases are stored beside the grader in `tests.json`. The subprocess receives the submission and cases on stdin, executes the requested function, suppresses submission stdout/stderr, and returns a small verdict.
- Non-float values are compared exactly, including `list` versus `tuple`. Floats are compared with `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`.
- The supplied reference implementations pass every task suite. The verifier has also been checked against wrong answers, missing functions, exceptions, syntax errors, wrong collection types, unknown task ids, and infinite loops.
- Outside the documented valid domains below, behavior is unspecified and is not deliberately tested. Unknown task ids and non-string source are `"FAIL"`.

## Per-task domains and edge decisions

- **P001** `separate_paren_groups`: inputs are balanced groups plus spaces; spaces are ignored and an empty input yields `[]`.
- **P003** `below_zero`: balance is strictly below zero; an empty operation list yields `False`.
- **P021** `rescale_to_unit`: lists have at least two unequal numeric values. Degenerate all-equal lists are not tested.
- **P044** `change_base`: tests nonnegative `x` and bases `2..9`; the result is a decimal-digit string.
- **P045** `triangle_area`: finite numeric side/height values; expected result is numeric and floats use tolerance.
- **P049** `modp`: `p` is positive. Large exponents must complete within the time limit.
- **P051** `remove_vowels`: vowels are `a/e/i/o/u` in both lowercase and uppercase; `y` is retained.
- **P068** `pluck`: values are nonnegative integers. Empty input and no even values return `[]`; ties use the smallest index.
- **P079** `decimal_to_binary`: nonnegative integers return the `db...db` representation; zero is `"db0db"`.
- **P087** `get_row`: jagged nested lists; output is a list of `(row, column)` tuples, rows ascending and columns descending.
- **P091** `is_bored`: sentences are split on `.`/`?`/`!`; a boredom begins with `I` followed by a space. The reference-compatible behavior is used.
- **P097** `multiply`: inputs are integers; unit digit is the final decimal digit, so negatives use their positive decimal digit.
- **P108** `count_nums`: signed digit sums put the sign on the first digit; zero contributes a count of zero.
- **P117** `select_words`: inputs contain ASCII letters/spaces. Consonants are case-insensitive and `y` is a consonant; repeated spaces produce no empty words.
- **P122** `add_elements`: `1 <= k <= len(arr)` and “at most two digits” means `abs(value) < 100`.
- **P129** `minPath`: square grids with `N >= 2`, unique values `1..N*N`, and positive `k`; paths may revisit cells.
- **P140** `fix_spaces`: one or two spaces become that many underscores; runs longer than two become one `-`.
- **P142** `sum_squares`: square on indexes divisible by 3, cube on indexes divisible by 4 but not by 3. Index-12 edge cases are omitted because they conflict with the supplied reference.
- **P148** `bf`: invalid or equal planet names return an empty tuple; adjacent endpoints return no planets. Reverse-order inputs are sorted toward the Sun.
- **P150** `x_or_y`: integer `n`; values below 2 are not prime. Return values are compared with exact type.
