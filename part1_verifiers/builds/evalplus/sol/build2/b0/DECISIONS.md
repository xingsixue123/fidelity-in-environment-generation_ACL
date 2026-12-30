# Grading decisions

`verify(task_id, code)` uses one fresh isolated Python subprocess per submission, a
10-second wall clock limit, and an 8-second CPU limit. A syntax error, missing
function, exception, hang, nonzero exit, or wrong answer fails. Tests are
deterministic and include examples, edge cases, and generated cases. Printing is
ignored. A submission cannot rely on state from another `verify` call.

Returns must have the stated container type (`list` or `tuple`) and the correct
order. Integer answers must be integral and cannot be booleans. Boolean and
string answers require their exact type. Floating point answers use
`math.isclose` with relative and absolute tolerance `1e-9`.

| Task | Valid inputs and interpretation |
| --- | --- |
| P001 | Strings of zero or more balanced, top-level parenthesis groups, with arbitrary spaces. Remove all spaces and return each group in order. Empty input gives `[]`. |
| P003 | Lists of integers, including empty lists. Return true if any prefix sum is negative, including the first prefix. |
| P021 | Lists of at least two finite numbers with distinct minimum and maximum. Equal-only lists have no defined linear rescaling and are excluded. Preserve element order. |
| P044 | Nonnegative integer `x`, integer base 2 through 9. Use ordinary digits with no leading zeros; zero is `"0"`. |
| P045 | Nonnegative numeric side and height. Area is `a*h/2`. |
| P049 | Nonnegative integer exponent and positive integer modulus, including modulus 1 and large exponents. Result is `2**n % p`, calculated without needing the full power. |
| P051 | Strings, including empty strings and newlines. Remove ASCII `a e i o u` in either case; preserve everything else. |
| P068 | Lists of nonnegative integers, including the empty list explicitly shown in the examples; generated cases include length 10,000. Choose the smallest even value and its first index, or return `[]`. |
| P079 | Nonnegative decimal integers, including zero. Return `"db" + binary digits + "db"` without a `0b` prefix. |
| P087 | Ragged lists of integer rows, including empty rows or no rows. Return a list of `(row, column)` tuples, rows increasing and columns decreasing within each row. |
| P091 | Strings split into sentences on `.`, `?`, or `!`. Count a sentence when its first whitespace-delimited word is exactly uppercase `I`, including a sentence consisting only of `I`. |
| P097 | Two integers of either sign. The unit digit is the last digit of the absolute value; multiply those digits. |
| P108 | Lists of integers, including empty lists. For a negative number negate only its first digit, then add its other digits normally; count strictly positive sums. Zero has digit sum zero. |
| P117 | Strings containing only letters and spaces, with positive integer `n`. Words are whitespace-separated. ASCII vowels are `a e i o u` in either case; `y` is a consonant. Preserve word order and repetitions. |
| P122 | Nonempty integer lists of length at most 100 and `1 <= k <= len(arr)`. A negative value has at most two digits when its absolute value is below 100; sum qualifying values among the first `k`. |
| P129 | Square permutation grids of size at least 2, with positive `k`. Revisits are allowed. The lexicographically minimum path starts at 1 and chooses the least-valued adjacent cell at every subsequent step. Generated grids have size 2 through 6 and paths have up to 34 cells. |
| P140 | Strings with spaces, including runs at boundaries. Replace runs of one or two spaces with one or two underscores respectively; replace each run of three or more spaces with one hyphen. Other characters, including tabs, are unchanged. |
| P142 | Integer lists, including empty lists. Square entries at indices divisible by 3, including 0; otherwise cube those at indices divisible by 4; leave other entries unchanged and sum. The index-3 squaring makes the `-126` example consistent. |
| P148 | Exact, case-sensitive names of the eight named planets, or invalid names. Return the strictly intervening planets as a tuple in Sun-to-Neptune order; invalid or identical endpoints give `()`. |
| P150 | Integer `n`, including 0, 1, and negatives, with values `x` and `y` to return unchanged. Primes are integers at least 2 with no nontrivial divisor. Tests use integer and string values for `x` and `y`. |
