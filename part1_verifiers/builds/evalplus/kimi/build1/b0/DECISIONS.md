# Grading decisions

`verifier.py` accepts only the 20 listed task ids. It runs every submission in a fresh `sys.executable -I` subprocess; submitted code is never executed by the parent process. Calls have an 18-second wall-clock limit, a 12-second CPU limit, a 1 GiB address-space limit, and process-group cleanup on timeout. Syntax errors, import-time exits or exceptions, missing functions, call exceptions, malformed results, and timeouts all produce `FAIL`. Standard output and error from submissions are discarded so prints do not affect grading.

Tests include every statement example, hand-written edge cases, and seeded randomized cases with independently computed expected results. Inputs are deep-copied before each call. Results are type-sensitive except for the two numerical tasks below; in particular, lists and tuples are not interchangeable. No requirement is imposed on whether a submission mutates its input. `P129` uses a separate dynamic-programming reference and was also checked against exhaustive path enumeration on small grids.

The documented domains below deliberately exclude inputs for which the statement has no meaningful or conventional answer. Random tests stay within practical numeric ranges, while selected larger values check that implementations do not rely only on the examples.

## P001 — `separate_paren_groups`

- Domain: strings consisting of balanced, non-overlapping parenthesis groups and ordinary spaces; the empty string is allowed.
- All spaces are removed. Each maximal depth-zero group, including its original parentheses, is returned in input order; nesting within a group is preserved.
- The expected result is an exact `list[str]`. Tests include empty input, adjacent groups, deep nesting, and randomized valid group trees with varied spacing.

## P003 — `below_zero`

- Domain: any list of Python integers, including empty.
- Starting at zero, operations are applied in order. The answer is true if any intermediate balance is strictly negative; reaching exactly zero is not enough, and later recovery does not erase an earlier violation.
- The result must be a `bool`. Random tests include repeated crossings and both negative and positive operations.

## P021 — `rescale_to_unit`

- Domain: finite numeric lists with at least two entries and at least two distinct values. Constant lists are excluded because no linear rescaling can make their sole value both 0 and 1.
- Each entry is compared with `(value - minimum) / (maximum - minimum)`, preserving order and duplicates.
- The result must be a list of real `int`/`float` values (booleans are not accepted), compared componentwise with relative and absolute tolerance `1e-9`. Tests include length two, descending input, negatives, duplicates, close values, and random floats.

## P044 — `change_base`

- Domain: nonnegative integers `x` and integer bases 2 through 9. Negative numbers and bases outside that conventional range are not graded.
- The result is the unsigned digit string without a prefix or separators; `change_base(0, base)` is `"0"`.
- Comparison is exact and requires `str`. Random large values and powers near base boundaries supplement the examples.

## P045 — `triangle_area`

- Domain: nonnegative integer or floating-point side lengths and heights, including zero.
- The expected value is `a * h / 2`. Either an `int` or `float` result is accepted when finite and within relative/absolute tolerance `1e-9`; booleans and nonnumeric results fail.
- Tests include zero, integer and fractional inputs, and randomized positive lengths.

## P049 — `modp`

- Domain: integers `n >= 0` and `p >= 1`.
- The result is the mathematical value `2**n mod p`, including `1 % p` for `n = 0` and always 0 for `p = 1`.
- The result must be an exact `int`. Tests include composite and prime moduli, modulus 1, zero exponent, random exponents, and large exponents to discourage naive repeated construction of huge powers.

## P051 — `remove_vowels`

- Domain: arbitrary strings.
- Only ASCII `a`, `e`, `i`, `o`, and `u`, in either case, are removed. Case, whitespace, newlines, punctuation, digits, `y`, and non-ASCII characters are preserved.
- The result is an exact `str`; randomized mixed-character strings supplement all examples.

## P068 — `pluck`

- Domain: lists of nonnegative integers. Empty input is allowed because its behavior is explicitly specified despite the conflicting length constraint.
- Return `[smallest_even_value, first_index_with_that_value]`, or `[]` if there is no even value. Zero is even.
- The exact list type, values, and index are required. Tests include all-odd lists, duplicate minima, zero, large values, and a 10,000-element boundary list.

## P079 — `decimal_to_binary`

- Domain: nonnegative decimal integers.
- Return `"db" + binary_digits + "db"`, with no `0b`, spaces, or leading zeroes beyond the single digit used for zero. Thus zero gives `"db0db"`.
- Comparison requires an exact `str`. Tests include powers of two, adjacent values, and random integers up to 160 bits.

## P087 — `get_row`

- Domain: arbitrarily ragged nested lists of integers and an integer target, including empty rows and matrices.
- Return `(row, column)` tuples for exact matches, with rows ascending and columns descending within each row.
- The outer list and inner tuple types are checked exactly. Tests include duplicates, negative values, absent targets, and randomized ragged matrices.

## P091 — `is_bored`

- Domain: arbitrary strings, using `.`, `?`, and `!` as sentence delimiters.
- After splitting at every delimiter, leading whitespace is ignored. A sentence counts when it starts with case-sensitive `I` as a complete word: the next character must be absent or a non-alphanumeric, non-underscore separator. Consequently `I`, `I am`, `I\tam`, and `I, perhaps` count, while `i am`, `I'm`, `Ill`, and `I2` do not. A final sentence needs no delimiter; empty fragments do not count.
- The result must be an exact `int`. Tests cover consecutive delimiters, newlines, tabs, mid-sentence `I`, and randomized sentence combinations.

## P097 — `multiply`

- Domain: any two integers, including negative values and zero.
- The unit digit is `abs(value) % 10`; return the product of the two unit digits. The result must be an exact `int`.
- Tests include mixed signs, two negative values, trailing zeroes, very large integers, and randomized values.

## P108 — `count_nums`

- Domain: lists of integers, including empty and zero.
- For a negative number, the leftmost digit is negated and later digits remain positive. For example, `-12` has sum 1 and counts, while `-11` has sum 0 and does not. Count entries whose signed digit sum is strictly greater than zero.
- The result must be an exact `int`. Random positive and negative values up to 12 digits supplement signed-digit edge cases.

## P117 — `select_words`

- Domain: strings containing only letters and spaces, and nonnegative integer `n`; zero is included as the useful empty-consonant boundary.
- Split on runs of spaces. ASCII vowels are case-insensitive, and every other letter—including `y`—is a consonant. Return original-case words containing exactly `n` consonants, in input order.
- The result must be an exact `list[str]`. Tests include empty input, repeated spaces, uppercase letters, `n = 0`, impossible counts, and randomized words.

## P122 — `add_elements`

- Domain: nonempty integer lists of at most 100 entries and `1 <= k <= len(arr)`.
- Inspect only the first `k` entries. Values from -99 through 99 inclusive have at most two digits; the sign is not a digit, so 100 and -100 are excluded. Sum qualifying entries, including negative ones.
- The result must be an exact `int`. Tests cover `k` at both ends, zero, signed two-digit boundaries, and randomized arrays.

## P129 — `minPath`

- Domain: square `N x N` grids with `N >= 2`, containing each integer from 1 through `N*N` exactly once, and positive integer `k`.
- A path visits exactly `k` cells, starts anywhere, moves only edge-wise, and may revisit cells. Minimize the complete value sequence lexicographically; `k = 1` therefore returns `[1]`.
- The exact `list[int]` is required. Tests include both examples, small 2x2 grids, long revisit paths, and randomized permutations up to 4x4. Expected paths are computed independently by exact-length dynamic programming.

## P140 — `fix_spaces`

- Domain: arbitrary strings.
- Runs of one or two ordinary spaces become the same number of underscores; every run of three or more becomes one hyphen. Other whitespace and characters are unchanged.
- The result must be an exact `str`. Tests include empty strings, runs around the 2/3 boundary, leading/trailing runs, tabs, newlines, and randomized runs.

## P142 — `sum_squares`

- Domain: lists of integers, including empty, using zero-based indices.
- Square entries at indices divisible by 3. Cube entries at indices divisible by 4 but not by 3; therefore indices divisible by 12 are squared. Leave all others unchanged and sum the results.
- The result must be an exact `int`. Tests include the examples, negative entries, indices 0 and 12, and randomized lists.

## P148 — `bf`

- Domain: two strings. Valid planet names are exactly the eight case-sensitive names in the statement.
- If either name is invalid, return `()`. Otherwise return planets strictly between their orbital positions, ordered from the Sun outward regardless of argument order. Equal or adjacent planets also produce `()`.
- The result must be a tuple, including the one-element form `("Venus",)`. Tests exhaust all 64 ordered valid-name pairs and include invalid names.

## P150 — `x_or_y`

- Domain: integer `n` and arbitrary return values `x` and `y`.
- Primes are integers greater than 1 with no positive divisors other than 1 and themselves. Negative integers, 0, and 1 are not prime. Return the original `x` object for prime `n`, otherwise the original `y` object.
- Tests use distinct integers and strings to check selection and require exact result type/value. Cases include small boundaries, squares, pseudoprime-revealing composites, large primes/composites, and randomized integers.
