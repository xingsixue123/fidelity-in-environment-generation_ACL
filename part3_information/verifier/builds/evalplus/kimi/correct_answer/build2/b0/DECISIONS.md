# Grading decisions

## General policy

Each call runs the entire submission in a fresh `sys.executable -I -B` subprocess. The worker has a 7-second parent timeout, a 5.5-second wall-clock alarm, a 5-second CPU limit, a 1 GiB address-space limit, and a 1 MiB file-size limit. Submission output is discarded. Syntax errors, import-time failures, missing or non-callable functions, exceptions, wrong results, timeouts, and invalid task ids all return `FAIL`; `verify` catches all exceptions and always returns `PASS` or `FAIL`.

Tests cover the statement examples plus boundaries and non-example cases. Inputs stay within the stated types and constraints unless noted below. All calls for a task share one worker, but each case receives fresh input values from the serialized suite. Numeric results use exact comparison except floating-point values, which use `math.isclose` with relative tolerance `1e-9` and absolute tolerance `1e-12`. Containers are compared recursively; list versus tuple, contents, and ordering must match. Other types, including `bool` versus `int`, must also match. No source-pattern checks are used, so alternate correct algorithms are accepted.

## Per-task suites

- **P001**: Valid balanced, non-overlapping parenthesis groups. Spaces are removed wherever they occur. Cases include empty input, empty/deep groups, adjacent groups, multiple groups, and repeated spaces. Group order and internal parentheses must be preserved.
- **P003**: Integer operation lists, including empty, zero-only, exact-zero balances, early/late negative balances, recovery after a negative balance, and large integers. Any strictly negative intermediate balance makes the result `True`.
- **P021**: Finite numeric lists of length at least two. Cases include negative values, duplicates, unsorted input, fractional values, and large/small scales. Equal-element lists map to all zeros. The linear transform must preserve input order.
- **P044**: Nonnegative `x` and bases 2 through 9. Zero is `"0"`; otherwise the result has no prefix, leading zeros, or separators. Cases cover single digits, powers, and values up to one million.
- **P045**: Numeric side/base and height, including zero and fractional values. The expected value is `a * h / 2`; integer and floating numeric results are accepted.
- **P049**: Nonnegative integer `n` and positive integer modulus `p`, including `p = 1`. Expected results are Python's modular `pow(2, n, p)`. Exponents up to 100000 discourage constructing enormous powers.
- **P051**: Arbitrary strings. Exactly ASCII `a e i o u` in either case are removed; punctuation, whitespace, digits, `y`, and non-ASCII letters are preserved. Order is unchanged.
- **P068**: Lists of nonnegative integers, including empty despite the inconsistent length constraint because the statement explicitly specifies empty behavior. Cases cover no evens, zero, duplicates, minimum at either end, and length-10000 inputs. Return the first index of the smallest even value, or `[]`.
- **P079**: Nonnegative integers only; negative behavior is unspecified and is not tested. Includes zero, powers of two and adjacent values, a large decimal value, and 100-bit values. Format is `db` + ordinary binary without leading zeros + `db`.
- **P087**: Ragged nested integer lists, empty rows/lists, duplicates, negative targets, and absent targets. Coordinates are ordered by row ascending and column descending within each row.
- **P091**: Sentences split on `.`, `?`, or `!`. Leading whitespace is ignored and the first word must be exactly uppercase `I`; contractions and words beginning with `I` do not count. Cases include mixed delimiters, repeated delimiters, newlines, and an unterminated final sentence.
- **P097**: Positive, negative, zero, and very large integers. Unit digits are absolute values (`abs(a) % 10` and `abs(b) % 10`), and their product is returned.
- **P108**: Integer arrays, including empty, zero, negatives, repeated digits, and large integers. For a negative number only its leading digit is negative; remaining digits are positive. Count strictly positive signed digit sums.
- **P117**: Strings containing letters and spaces and nonnegative integer `n`. Words are whitespace-separated; ASCII vowels are case-insensitive and `y` is a consonant. Tests include empty/blank strings, zero consonants, mixed case, and repeated spaces. Original word spelling and order are preserved.
- **P122**: Nonempty integer arrays with `1 <= k <= len(arr)`, including negative values and boundary values `+/-99` and `+/-100`. Sum only values whose absolute value is below 100 among the first `k` entries.
- **P129**: Valid square permutation grids with `N >= 2` and positive `k`, including paths longer than `N*N` that revisit cells. Cases cover both examples, 2x2 through 5x5 grids, and a 10x10 grid with `k = 60`. Expected paths are independently checked by exhaustive search on small instances and lexicographic dynamic programming on larger ones.
- **P140**: Arbitrary strings, with runs of literal ASCII spaces of lengths 1, 2, 3, and 4 at starts, ends, and between text. Runs of one/two become underscores; longer runs become one hyphen. Tabs, newlines, and nonbreaking spaces are unchanged.
- **P142**: Integer lists, including empty, negative entries, zero, and indices divisible by 3, 4, both, and neither. Index-0 behavior and precedence of squaring at indices divisible by 12 are tested.
- **P148**: Every ordered pair of the eight valid names, including identical and adjacent planets, plus invalid names, wrong case, and empty strings. Results contain only strictly intervening planets in sun-proximity order; invalid input gives an empty tuple.
- **P150**: Integer `n`, including negatives, 0, 1, small primes/composites, pseudoprime-like composites, and values around 100000. Arbitrary JSON-representable `x` and `y` values verify that the selected value itself is returned. Primality has its standard definition; values below 2 are not prime.
