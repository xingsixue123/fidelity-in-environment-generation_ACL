# Grading decisions

Each submission is loaded once in a fresh Python subprocess. The required function is then called on boundary cases and deterministic generated cases. Calls receive separate copies of their inputs. Any syntax error, missing function, exception, wrong result, CPU overrun, or wall timeout fails. The wall limit is 12 seconds per `verify` call and the child CPU limit is 9 seconds. Submission output is ignored. Source length is capped at 1,000,000 characters. Cases are deterministic for reproducibility.

Lists and tuples must have the requested outer type, and strings and booleans must have their requested types. Integral results are compared exactly. Floating results use `math.isclose` with relative and absolute tolerance `1e-9`.

| Task | Valid inputs and interpretation | Expected result |
| --- | --- | --- |
| P001 | Balanced groups made of parentheses, with optional literal spaces, including no groups. | Remove spaces and return top-level groups in order as a list of strings. |
| P003 | Lists of integer operations, including empty lists. | Boolean indicating whether **any prefix** has negative sum. |
| P021 | Finite number lists of length at least two. Equal-valued lists are included. | Rescale using `(x-min)/(max-min)`; when all values are equal, return zeros. Compare each element approximately. |
| P044 | Nonnegative integer `x`, integer base 2 through 9. | Base representation as a string, without leading zeroes; zero is `"0"`. |
| P045 | Nonnegative finite side length and height, integers or floats. | `a*h/2`, compared approximately. |
| P049 | Nonnegative integer exponent `n` and positive integer modulus `p`, including `p=1` and large `n`. | `2**n % p`, compared exactly. |
| P051 | Strings of ordinary ASCII letters, digits, spaces and punctuation. | Remove both cases of `a,e,i,o,u`; preserve every other character and its order. |
| P068 | Lists of nonnegative integers, including empty lists as explicitly described. | `[smallest_even_value, first_index]`, or `[]`. |
| P079 | Nonnegative decimal integers, including zero. | Binary digits enclosed by literal `db` on each side; zero is `db0db`. |
| P087 | Ragged lists of integer rows, including empty rows and no rows; integer target. | List of `(row, column)` tuples, rows ascending and columns descending within each row. |
| P091 | Strings of word sentences delimited by `.`, `?`, or `!`, including empty text. Tested `I` starters have another word after `I`. | Count sentences whose first whole word is uppercase `I`; surrounding spaces do not matter. |
| P097 | Integer pairs, including negatives and zero. | Product of the units digits of the absolute values. |
| P108 | Lists of integers, including empty lists. | Count entries with positive signed digit sum. A negative number negates only its first digit, as specified. |
| P117 | Letters and spaces only, with a natural consonant count (zero included); repeated spaces allowed. | List of matching words in input order, retaining spelling. Both cases of `a,e,i,o,u` are vowels; `y` is a consonant. |
| P122 | Integer lists of length 1 through 100, with `1 <= k <= len(arr)`. | Sum among the first `k` elements for which `abs(value) < 100`; the sign is excluded from digit count. |
| P129 | Square grids of size 2 through 5 containing each number `1..N*N` exactly once; positive path length, which may exceed the cell count. | Lexicographically smallest sequence of exactly `k` visited values. Revisiting cells is allowed; each step is edge-adjacent. |
| P140 | Arbitrary text; only literal spaces are transformed. | A run of one or two spaces becomes the same number of underscores; a run of three or more becomes one hyphen. Other whitespace stays unchanged. |
| P142 | Lists of integers, including empty lists. | Square values at indexes divisible by 3, otherwise cube values at indexes divisible by 4, and sum. Index zero is divisible by 3. The written `[-1,-5,2,-1,-5]` example says `-126`, but the rule and supplied reference yield `-128`; the rule governs. |
| P148 | Exact case-sensitive names of the eight listed planets, and invalid strings. | Tuple of strictly intermediate planets in Sun-to-Neptune order, regardless of argument order; invalid names and equal endpoints give `()`. The one-planet example's parenthesized string is treated as a singleton tuple, following the stated return type. |
| P150 | Integer `n`, including zero and negatives; `x` and `y` are integer or string values. | Return `x` exactly if `n` is prime and `y` otherwise; values below 2 are not prime. |
