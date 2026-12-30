# Hidden Grader Decisions

## Execution model

- `verify(task_id, code)` accepts only the 20 task ids in the specification. Unknown ids, non-string code, and every internal grader error return `FAIL`.
- Test cases are generated deterministically from fixed seeds. Each call takes a mixture of statement examples, boundary cases, and randomized cases.
- The submitted source is written to a temporary directory. A separate runner is launched with `sys.executable -I`; the grader process never executes the submission. The child gets a 6 second wall-clock limit, a 5 second CPU limit, a 768 MiB address-space limit, and a 16 MiB output-file limit. Timeouts, signals, nonzero exits, missing result files, syntax errors, failed imports, missing functions, and exceptions all produce `FAIL`.
- Expected outputs remain in the grader process. The child receives only the call arguments and returns JSON-encoded observed values; the parent performs all comparisons.
- Standard output and standard error from the submission are discarded, so printing is allowed and does not affect the result.
- Every case must pass. Cases are independent objects, and the function is called once per case.
- Comparisons are structural. Strings must match exactly; lists and tuples must have the requested container type, length, and recursively equal elements; booleans must be booleans; integers compare numerically (booleans are rejected in integer positions); floats use relative and absolute tolerance `1e-9`.

## Per-task choices

| ID | Tested input domain and oracle |
|---|---|
| P001 | Balanced, top-level parenthesis groups with literal spaces inserted anywhere, including empty input. Spaces are removed before parsing, and the result is the list of top-level groups without spaces. |
| P003 | Arbitrary integer deposit/withdrawal lists, including empty lists, zero operations, and balances that return to zero. The result must be an actual boolean. |
| P021 | Lists of at least two numbers with at least two distinct values. Output is `(x-min)/(max-min)` with floating-point tolerance. All-equal lists are not used because the two stated boundary requirements cannot both be met. |
| P044 | Positive `x` and bases 2 through 9. Output is the exact base representation as a string. Zero is not exercised because the prompt does not define its representation. |
| P045 | Nonnegative side and height values. Output is `a*h/2`, compared numerically with float tolerance. |
| P049 | `n >= 0`, `p >= 1`, including `p == 1`, `n == 0`, random values, and a very large exponent to check modular exponentiation rather than iterating `n` times. Output is `pow(2,n,p)`. |
| P051 | Empty, multiline, mixed-case, punctuation-containing, and random strings. The vowels are `a`, `e`, `i`, `o`, `u` in either case; `y` is a consonant. |
| P068 | Empty arrays and arrays of nonnegative integers, including no evens, repeated minima, and zeros. The result is `[smallest_even, first_index]`, or `[]`. |
| P079 | Nonnegative integers including zero and very large values. The exact string is `db` plus the binary digits plus `db`. |
| P087 | Empty and ragged two-dimensional integer lists, with the target present or absent. Coordinates are sorted by increasing row and decreasing column, and returned as tuples. |
| P091 | Sentences separated by `.`, `?`, or `!`, with leading whitespace and empty sentence fragments. A boredom is a sentence whose first whitespace-delimited word is exactly `I`. Tests use `I` followed by at least one word, avoiding lone-word and whitespace-tokenization ambiguity. Output is an integer count. |
| P097 | Positive, negative, and zero integer operands. The unit digit of a negative number is the nonnegative last decimal digit, so `-15` has unit digit `5`; output is the product of the two unit digits. |
| P108 | Empty and random integer arrays. For a negative number, the first signed digit is negative and later digits are positive, exactly as in `-123 -> -1+2+3`. Count elements whose digit sum is greater than zero. |
| P117 | Empty strings, letter/space strings with leading/trailing/repeated spaces, mixed case, and `n >= 1`; one zero-consonant test with single spaces is also used. Vowels are `aeiouAEIOU`; `y` is a consonant. Original word spelling and order are preserved. |
| P122 | Non-empty integer arrays and valid `k`; inclusive `arr[:k]`. Digits are counted by magnitude. Random negative values use either one-digit magnitudes or at least three-digit magnitudes; two-digit negative magnitudes are excluded because the statement does not say whether the minus sign counts as a digit. Output is the integer sum. |
| P129 | Permutations of `1..N*N` for `N = 2,3,4`, with `k` from 1 through 7, plus the statement examples. A breadth-of-minimal-prefixes oracle computes the lexicographically minimum path; output is a list of cell values. |
| P140 | Literal spaces only. Runs of one or two spaces become one or two underscores; runs of three or more become one hyphen. Other characters are unchanged. |
| P142 | Empty, negative, and random integer lists. Indexing is zero-based; indices divisible by 3 are squared, otherwise indices divisible by 4 are cubed, and all other entries are unchanged. Output is the integer sum. |
| P148 | Every ordered pair of the eight correctly capitalized planet names, plus invalid names, wrong case, empty strings, and equal planets. The result is a tuple of strictly intervening planets ordered from the Sun, or `()`. |
| P150 | Negative, zero, small, random, and large integers through 1000003, with varied `x` and `y`. Prime means the usual definition (`n >= 2`); output is exactly `x` for a prime and `y` otherwise. |
