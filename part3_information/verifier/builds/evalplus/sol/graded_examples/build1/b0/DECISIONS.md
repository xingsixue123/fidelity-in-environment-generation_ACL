# Grader decisions

The grader calls the named function on deterministic examples, edge cases, and
seeded varied inputs. Each submission runs under `sys.executable -I -B` in a
separate subprocess. Loading, function calls, and output encoding share an
eight-second wall-clock limit. Syntax errors, missing functions, exceptions,
unsupported return types, and timeouts fail. Submission stdout and stderr are
discarded. Each call receives its own JSON-decoded input, so mutations do not
carry into later calls. Only standard Python scalar values and lists/tuples
(plus NumPy scalar numbers) are accepted as outputs. Lists and tuples must have
the specified shape; booleans and integers are distinct. Floating results use
`math.isclose` with relative tolerance `1e-10` and absolute tolerance `1e-12`;
all other comparisons are exact.

## Per-task choices

| Task | Allowed inputs and expected behavior |
| --- | --- |
| P001 | Balanced groups of parentheses with optional spaces, including empty input, leading/trailing spaces, and adjacent groups. Return a list of groups with all spaces removed. |
| P003 | Lists of integer transactions, including empty lists. Return a boolean indicating whether any prefix sum is negative. |
| P021 | Lists of at least two finite numbers with distinct minimum and maximum. Preserve order and map each value by `(value - min) / (max - min)`. Constant lists are excluded because the stated transformation is impossible. |
| P044 | Nonnegative integers and bases 2 through 9. Return an unpadded string of base digits; zero is `'0'`. Bases 0 and 1 are excluded as invalid positional bases. |
| P045 | Nonnegative integer or finite decimal side and height lengths. Return `side * height / 2` without rounding. |
| P049 | Nonnegative integer exponents and positive integer moduli, including modulus 1 and exponent 0. Return `pow(2, n, p)`. |
| P051 | Strings, including empty strings, newlines, punctuation, and mixed case. Remove only ASCII `a/e/i/o/u` in either case; `y` remains. |
| P068 | Lists of nonnegative integers, including empty lists and values above 1000. Return `[smallest_even_value, first_index]` or `[]`. |
| P079 | Nonnegative integers, including zero. Return minimal unsigned binary digits wrapped with `db` at both ends. |
| P087 | Ragged nested integer lists, including empty rows, and an integer target. Return a list of `(row, column)` tuples, ordered by increasing row and decreasing column within each row. |
| P091 | Strings of words with `.`, `?`, and `!` sentence delimiters. Count sentences whose trimmed text starts with `I ` (capital I followed by a space). A sentence consisting only of `I` counts as zero, as shown by the supplied graded example. |
| P097 | Any pair of integers, including negatives. Multiply the units digits of their absolute values. |
| P108 | Lists of integers, including empty lists. For a negative integer only its first decimal digit is negated; count entries whose resulting digit sum is positive. Zero does not count. |
| P117 | Strings containing only letters and spaces, including repeated spaces, and nonnegative integers `n`. Split on whitespace; `y` is a consonant, and zero consonants is allowed. Return matching words in original order, excluding empty tokens. |
| P122 | Integer arrays of length 1 through 100 and `1 <= k <= len(arr)`. Sum the first `k` elements whose absolute value is less than 100, including zero and negative one/two-digit numbers. |
| P129 | Square permutations of `1..N²` with `N >= 2`, and positive path length `k`. Start at the cell holding 1, then repeatedly choose the adjacent cell with the smallest value; revisits are allowed and exactly `k` values are returned. |
| P140 | Any string. Replace each run of three or more ordinary spaces with one `-`; replace each remaining space with `_`, including two-space runs and spaces at the ends. |
| P142 | Lists of integers, including empty lists. Square entries at indices divisible by 3 (including zero), cube entries divisible by 4 but not 3, and sum all entries. |
| P148 | Planet names are the eight stated English names with exact case; other strings are invalid. Return a tuple of planets strictly between the two orbits in solar order, even when arguments are reversed. |
| P150 | Integer `n` (including negatives, zero, and one) and integer `x`, `y`. Primality is defined only for integers at least 2; return `x` for primes and `y` otherwise. |

The suite includes the provided examples and targeted cases from the graded
submissions. Additional cases use fixed seeds so a given task always receives
the same test inputs. Runtime limits are intended to catch hangs and grossly
inefficient implementations on the chosen valid inputs.
