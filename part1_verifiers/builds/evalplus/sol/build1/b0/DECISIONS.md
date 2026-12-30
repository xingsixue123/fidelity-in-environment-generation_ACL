# Grading decisions

The verifier uses deterministic examples, boundary cases, and seeded generated cases. Each submission runs in a fresh isolated Python subprocess. A wrong value, exception, missing function, syntax error, or timeout fails the entire submission. The wall clock limit is 9 seconds per call; the child also has a 7-second CPU limit and a 1 GiB address-space limit. Calls receive fresh copies of their arguments. Printing is allowed. Outputs are checked against the forms requested by each statement: lists, tuples, strings and booleans must have the named type; integer results must be integers; numeric area and rescaling results use a small floating-point tolerance.

| Task | Valid inputs and output decision |
| --- | --- |
| P001 | Balanced concatenated parenthesis groups, optionally separated or interspersed with ordinary spaces, including the empty string. Return each complete group in a list, with all spaces removed. |
| P003 | Lists of integer transactions, including empty lists and zero transactions. A negative balance at **any prefix** returns `True`. |
| P021 | Lists of at least two finite numeric values with distinct minimum and maximum. Preserve order and compute `(x - min) / (max - min)` as a list. Equal-only lists are excluded because the requested transform cannot map one value to both 0 and 1. |
| P044 | Nonnegative integers and bases 2 through 9. Use ordinary positional digits without a prefix; zero is `"0"`. Base 1 and negatives are outside the stated conversion's clear domain. |
| P045 | Nonnegative finite integer or float lengths. Return `a*h/2`; integer and float numeric results are accepted within tolerance. |
| P049 | Nonnegative integer exponents and positive integer moduli, including modulus 1. Return the integer `2**n % p`. Large exponents test modular arithmetic. |
| P051 | Any strings. Remove ASCII `a,e,i,o,u` and their uppercase forms, preserving all other characters, spaces, tabs, and newlines. |
| P068 | Lists of nonnegative integers, including empty lists as explicitly shown. Return `[]` if no even element exists, otherwise `[smallest_even, first_index]`. |
| P079 | Nonnegative integers, including zero. Return `"db" + binary_digits + "db"`; zero has binary digits `0`. |
| P087 | Ragged lists of integer rows, including empty matrices and rows. Return a **list of coordinate tuples**; rows ascend, columns descend within each row. |
| P091 | Strings of whitespace-separated words and sentences delimited by `.`, `?`, or `!`. Count a sentence if, after leading whitespace, its first complete word is `I`. Empty sentences do not count. Tests use ordinary spaces and letters around the word boundary. |
| P097 | Integer inputs, including negatives. The unit digit is the last digit of the magnitude (`abs(n) % 10`); return the integer product. |
| P108 | Lists of integers, including empty lists. A negative integer's leading magnitude digit contributes negatively and every later digit contributes positively; zero's digit sum is zero. Count strictly positive signed sums. |
| P117 | Strings containing only letters and spaces, with natural-number consonant targets including zero. Split on runs of spaces, preserve word order and duplicates, count every letter outside ASCII vowels as a consonant (including `y`). |
| P122 | Nonempty integer lists with `1 <= k <= len(arr)`. Consider only the first `k` entries; an integer has at most two digits if its absolute value is below 100, including zero and negatives. Return their sum. |
| P129 | Square grids of size at least 2, each containing a permutation of `1..N*N`, and positive path lengths. Repeated cells are allowed. The lexicographically least path starts at value 1 and repeatedly takes the smallest adjacent value; return the visited values as a list. |
| P140 | Any strings with ordinary ASCII spaces. Runs of one or two spaces become the same number of underscores; a run of three or more becomes one hyphen. All other characters are preserved. |
| P142 | Lists of integers, including empty lists. Square indices divisible by 3 (including 0), otherwise cube indices divisible by 4, otherwise leave values unchanged, and sum. Divisibility by 3 takes priority at indices divisible by both. |
| P148 | Planet names are exactly the eight names and capitalization given in the statement. Return the intervening names in Sun-to-outward order as a tuple, regardless of argument order. Invalid names or equal endpoints produce `()`. |
| P150 | Integer `n` and arbitrary `x`, `y` values. Primes are positive integers greater than 1 with no nontrivial divisor. Return the supplied `x` for primes, otherwise `y`, preserving the value. |
