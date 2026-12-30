# Grading decisions

Every task has a fixed, deterministic set of inputs; there is no fresh randomness or hash seed variation. The inputs are listed or generated with fixed seeds in `verifier.py`. The full submitted source runs once, as `__main__`, in an isolated Python subprocess. Its imports, definitions, and top-level statements all execute. No statement imports or Markdown extraction are added. All test calls then run in that same process, with independently decoded arguments. Input mutation is allowed; only return values are graded.

Each top-level execution and each function call has a 4 second wall-clock timer. The whole subprocess has a 29 second wall-clock cap. It also has a 28/29 second CPU limit, a 2 GiB address-space limit, an 8 MiB output-file limit, and a 2 MB source-size cap. Ordinary prints go to `/dev/null`. The child uses an empty temporary working directory and Python isolated mode. These are best-effort limits, not a full security sandbox. Crashes, unsupported return values, malformed output, and timeouts fail. The verifier catches all errors and returns `FAIL`.

For all tasks except P021 and P045, comparison uses Python `==` on built-in values and preserves list versus tuple distinctions. Thus exact numeric equals such as `True == 1` and `6 == 6.0` pass. NumPy numeric scalars are converted to their corresponding Python scalars. P021 and P045 compare numeric outputs within absolute error `1e-6`; P021 must return a list of the right length. Arrays and other unsupported return types fail. Non-finite floats fail.

| Task | Valid inputs and expected behavior |
| --- | --- |
| P001 | Balanced, separate groups of parentheses, optionally with U+0020 spaces, including the empty string. Remove spaces and return each top-level group in order. Nesting reaches 18. |
| P003 | Lists of integer account operations, including empty lists and values around `10**9`. Return whether any prefix sum is negative. |
| P021 | Lists of at least two finite numeric values, with distinct minimum and maximum. Scale each element by `(x-min)/(max-min)` and preserve order; duplicates and negative values occur. |
| P044 | Nonnegative `x`, including zero, and bases 2 through 9. Return conventional base digits as a string, including `'0'` for zero. Negative `x` is outside the tests. |
| P045 | Nonnegative finite side lengths and heights. Return half their product within absolute error `1e-6`. |
| P049 | `n` from 0 to 1,050,000 and `p` from 1 to 1,050,000. Return `2**n % p`; composite and even moduli occur, and `p=1` always yields zero. Linear-time implementations can finish within the time limit. |
| P051 | Remove only ASCII `aeiouAEIOU`. Keep `y/Y`, non-ASCII characters, tabs, newlines, and carriage returns. Empty and long strings occur. |
| P068 | Lists of nonnegative integers, including empty lists. Return `[minimum even value, earliest index]`, or `[]` when there is no even value. |
| P079 | Nonnegative integers through about `10**31`. Return `'db' + binary digits + 'db'`, including `'db0db'` for zero. |
| P087 | Ragged grids, including empty grids and rows, at most 8 by 14. Return coordinate tuples, increasing row and decreasing column within each row. The result itself is a list. |
| P091 | Delimit sentences with `.`, `?`, or `!`, even with no following space. After surrounding whitespace is stripped, count a sentence only when it starts with capital `'I '`; `'I'` alone and lowercase `'i '` do not count. `'I,'` and `"I'm"` are outside the tests. |
| P097 | Integer inputs of either sign, through about `10**10`. Multiply the decimal last digits of their absolute values; the sign is ignored. |
| P108 | Integer lists including empty lists, with magnitudes up to about `10**85`. For negatives, negate only the first digit; count elements whose resulting digit sum is positive. Zero is not counted. |
| P117 | ASCII letters and U+0020 spaces, including empty strings and repeated spaces. Return words with exactly `n` consonants, in original order, including duplicates. ASCII vowels are `aeiouAEIOU`; `y/Y` are consonants. `n=0` is tested. |
| P122 | Nonempty integer lists with `1 <= k <= len(arr)`. Sum first-`k` elements whose absolute values are at most 99. The sign is not a digit, so `-10` through `-99` qualify. |
| P129 | Square permutations of `1..N*N`, with `N` from 2 to 5 and `k` from 1 to 25. Neighbor moves may revisit cells. Return lexicographically smallest value sequence, starting at 1 and taking the least-valued adjacent cell at each step. |
| P140 | Replace runs of one or two U+0020 spaces with the same number of underscores; runs of three or more become one hyphen. Tabs, newlines, and Chinese characters remain unchanged. |
| P142 | Integer lists, including empty lists and elements up to 3 billion. Square entries at indices divisible by 3, otherwise cube those at indices divisible by 4, and leave other entries intact; return the exact integer sum. |
| P148 | Use the eight capitalized planet names in the stated order. Return a tuple of planets strictly between the two, sorted toward the Sun first. Invalid names, equal names, and adjacent planets return `()`. Lowercase and padded names are outside the tests. |
| P150 | Integer `n` from -101 through 7921. Return `x` exactly when `n` is prime; return `y` for every nonprime, including `n <= 0` and `n=1`. |

Where the original benchmark's behavior might differ, these choices follow the task statements and the task owner's explicit answers.
