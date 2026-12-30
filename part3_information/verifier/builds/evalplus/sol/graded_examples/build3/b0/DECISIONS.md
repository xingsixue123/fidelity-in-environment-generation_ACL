# Grader decisions

`verify(task_id, code)` runs the full submitted source in a separate isolated Python subprocess using `sys.executable -I`. It invokes the named function on deterministic boundary, example, and generated cases. A missing function, load or call exception, mismatched result, or process timeout is a failure. Standard output and error are discarded. Each call has a five second subprocess limit and a 768 MiB address space limit; timeout kills its process group. The verifier catches its own errors and returns `FAIL`. One call normally completes in well under a second.

The cases below follow the task statements and their supplied graded examples. Sequence and string results must have the requested Python type. Integer results must be integers; Boolean results must be Booleans. Float results use `math.isclose` with relative and absolute tolerance `1e-9` to allow harmless evaluation order differences while rejecting rounded answers. Inputs are passed as ordinary Python lists, strings, integers, and floats.

| Task | Valid inputs and expected result | Key cases |
| --- | --- | --- |
| P001 | Balanced parenthesis groups with arbitrary spaces. Return each top level group with spaces removed, in order, as a list of strings. | Empty input, spaces inside and between groups, adjacent groups, nesting. |
| P003 | Any finite list of integer deposits and withdrawals. Return whether a running balance, initially zero, ever becomes negative. | Empty list, zero balances, early and late negative prefixes. |
| P021 | Lists of at least two finite numbers with distinct minimum and maximum. Return `(x - min)/(max - min)` for each item. Equal valued lists are excluded because the requested transform is undefined. | Descending order, negatives, two items, fractional values. |
| P044 | Nonnegative integer `x` and integer base 2 through 9. Return digits as a string, without leading zeroes except for zero itself. | Zero, one, base powers and larger numbers. |
| P045 | Nonnegative integer or finite float side and height. Return `a*h/2`. | Fractional dimensions and zero area; no rounding to fixed decimal places. |
| P049 | Nonnegative integer exponent `n`, positive integer modulus `p`. Return `2**n % p`. | Zero exponent, modulus one and two, large exponents. |
| P051 | String of any characters. Remove ASCII `a e i o u` in either case and retain all other characters in order. | Empty string, `y`, mixed case, whitespace and punctuation. |
| P068 | List of nonnegative integer nodes, including empty list as explicitly allowed. Return `[smallest_even_value, earliest_index]` or `[]`. | Zero, ties, odd only, even values above 1000, long list. |
| P079 | Nonnegative integer decimal input. Return lowercase `db` wrappers around the shortest binary representation. | Zero is `db0db`; powers of two and large values. |
| P087 | Ragged nested lists of integers and integer target. Return a list of `(row, column)` tuples, rows increasing and columns decreasing within each row. | Empty rows, repeated targets, no matches, negative values. |
| P091 | Sentences delimited by `.`, `?`, or `!`. Count sentences whose trimmed text begins with the separate word `I` followed by a space. The reference examples show that a lone `I` counts as zero. | All three delimiters, multiple sentences, lone `I`, leading spaces. |
| P097 | Any integer pair. Multiply the unit digits of their absolute values. | Negative inputs and zero unit digits. |
| P108 | Lists of integers. Count entries with positive signed digit sum: for a negative value, only its leading digit is negative. | Zero, negative one digit values, negative multi digit values. |
| P117 | Strings containing only letters and spaces; natural `n` includes zero. Return words with exactly `n` consonants, preserving word case and order. Consonants are ASCII letters other than `a e i o u` (including `y`); repeated spaces are separators, not empty words. | Zero consonants, repeated spaces, mixed case, `y`. |
| P122 | Nonempty integer array and `1 <= k <= len(arr)`. Sum the first `k` entries whose absolute value is below 100. | Negative two digit values, `-100`, 100, truncation at `k`. |
| P129 | Square `N >= 2` permutation grid of 1 through `N*N`, and positive `k`; revisits are allowed. Return the lexicographically smallest value path of exactly `k` cells. Since values are unique, it starts at 1 and repeatedly chooses the lowest valued adjacent cell. | `k=1`, boundary starts, revisits, varied grids and lengths. |
| P140 | Any string; replace runs of one or two literal spaces with that many underscores, and each run of three or more spaces with one hyphen. | Leading/trailing and long runs, untouched punctuation. |
| P142 | Lists of integers, including empty. Square entries at indices divisible by 3; otherwise cube those at indices divisible by 4; leave others unchanged, then sum. | Index zero and index 12 precedence, negatives, empty list. |
| P148 | Two strings. For valid exact planet names, return the planets strictly between them as a tuple in Sun order; otherwise return `()`. | Every pair of eight planets, identical names, invalid or mismatched case. |
| P150 | Integer `n` and integer return values `x`, `y`. Return `x` if `n` is prime, else `y`. Values below 2, including negatives, are nonprime. | Negative and zero values, primes, composites and squares. |

All 60 supplied graded example submissions were run through this verifier. Its verdicts matched the supplied 40 `FAIL` and 20 `PASS` labels.
