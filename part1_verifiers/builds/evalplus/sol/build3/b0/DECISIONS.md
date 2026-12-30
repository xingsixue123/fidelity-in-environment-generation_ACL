# Grading decisions

Each `verify` call builds deterministic fixed and seeded test cases, runs the submitted source once in a fresh `sys.executable -I` subprocess, and calls the named function on those cases. Import errors, syntax errors, missing functions, exceptions, nonzero exits, and timeouts fail. The whole child process has a 10 second limit. Its ordinary output is discarded. Each call normally completes much faster. The grader catches its own errors and returns `FAIL`.

Required container types follow the statements: lists where a list is requested, tuples for `bf` and for each coordinate returned by `get_row`. Strings and booleans require their exact types; integer results accept integer scalars (including numpy integer scalars, but not `bool`). `triangle_area` and `rescale_to_unit` accept real numeric scalars within `1e-9` absolute and relative tolerance. Tests use finite inputs. The suites include examples, boundaries, and seeded combinations. The decisions below define the tested valid domain where the statement leaves it open.

| Task | Inputs, expected behavior, and interpretation |
| --- | --- |
| P001 | Balanced parentheses and spaces, including empty input and spaces inside or between groups. Remove spaces and split at depth zero. |
| P003 | Any list of integers, including empty. Return true as soon as a running sum is negative, even if it later recovers. |
| P021 | Lists of at least two finite numbers with distinct minimum and maximum. Preserve order and map each value by `(x-min)/(max-min)`. The statement does not define the constant-list case, so it is excluded. |
| P044 | Nonnegative integers and bases 2 through 9. Zero is represented by `"0"`; use ordinary digits without leading zeros. |
| P045 | Nonnegative finite side and height, including zero. Area is `a*h/2`. |
| P049 | Nonnegative exponent and positive modulus, including 1. Compute `2**n % p`; very large exponents test modular arithmetic. |
| P051 | Remove ASCII `a,e,i,o,u` in both cases. Preserve every other character, including `y`, whitespace, punctuation, and digits. |
| P068 | Nonnegative integer lists, including empty as explicitly exemplified despite the stated lower length bound. Pick the smallest even value, then its first index; return `[]` if absent. |
| P079 | Nonnegative decimal integers, including zero. Wrap the usual binary representation (no `0b` prefix) with `db` on both ends. |
| P087 | Ragged lists of integers, including empty rows and empty outer list. Return `(row, column)` tuples ordered by ascending row and descending column within a row. |
| P091 | Split sentences at `.`, `?`, and `!`; ignore leading whitespace. Count a sentence if its first whole word is uppercase `I`. Lowercase `i` and words starting with `I` do not count. |
| P097 | Any integers, including negative. The unit digit is the final digit of the absolute value, as in the `-15` example. |
| P108 | Any list of integers, including empty. For a negative number, negate only the first decimal digit; zero has digit sum zero. Count sums strictly greater than zero. |
| P117 | Strings of letters and spaces and natural `n`, including zero. Split on spaces, count consonants as letters other than `a,e,i,o,u` without case distinction (`y` is a consonant), and preserve word order and duplicates. |
| P122 | Nonempty integer list and `1 <= k <= len(arr)`. An integer has at most two digits iff `abs(x) < 100`; include negatives and zero. Inspect only the first `k` entries. |
| P129 | Square permutation grids of size at least 2 and positive `k`. Paths can revisit cells. Compare the full sequences lexicographically; after starting at 1, repeatedly choose the least valued adjacent cell. |
| P140 | Replace each run of one or two literal spaces by that many underscores, and each run of three or more spaces by one hyphen. Other whitespace is unchanged. This applies at string ends too. |
| P142 | Indexing begins at zero. Square indexes divisible by 3 (including 0); cube indexes divisible by 4 but not 3; leave others unchanged, then sum. The example `[-1,-5,2,-1,-5]` claims `-126`, but the stated rule yields `-128`; the stated rule governs grading. |
| P148 | The eight named planets are case sensitive. Return planets strictly between the inputs in Sun order, regardless of argument order. Equal or invalid names give an empty tuple. |
| P150 | Integers below 2, including negatives, are not prime. For larger integers, primality has its standard meaning; return the supplied `x` or `y` value. Tests use integer and string choices for `x` and `y`. |
