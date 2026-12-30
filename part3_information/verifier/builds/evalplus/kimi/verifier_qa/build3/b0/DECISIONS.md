# Grading decisions

## Execution and comparison

- The fixed cases in `verifier.py` are the complete test set. Each `verify` call starts one fresh Python subprocess with isolated interpreter flags, and all cases for that call share its submission module state. Argument values are deep-copied before each call, so mutation is harmless.
- The complete source is compiled and executed without added imports, code-fence removal, or other preprocessing. Top-level code runs, but `__name__` is `__submission__`, so an `if __name__ == '__main__'` demo block does not run. Syntax errors, top-level exceptions, missing functions, calls that raise, and invalid results all fail.
- A case has a 4-second wall-clock limit (an alarm also interrupts blocking Python/C calls), with a small scheduling margin at the end. A 28-second parent timeout and a 25-second CPU limit bound the entire worker. The worker has a 512 MiB address-space limit and runs in its own process group, which is killed on timeout. Submission output is discarded. These are best-effort resource controls, not a security sandbox.
- Except where noted below, results use Python `==`. Thus equal values of different numeric types pass, while tuples do not equal lists and an array with ambiguous equality fails. P021 additionally requires a list, and P045 requires a scalar numeric result.

## Per-task decisions

- **P001:** Empty input returns `[]`; spaces are removed, groups remain nested and ordered, and tests include depth 18 and many groups. Spaces-only input is not tested.
- **P003:** Empty and zero-balance-only inputs are false; any strictly negative intermediate balance is true. Tests include zero operations and cumulative balances using magnitudes through 1e9.
- **P021:** Inputs have at least two elements and a nonzero range. The result must be a list of matching length; each value has absolute tolerance 1e-6. Exact 0.0 and 1.0 endpoints are not required. Repeated and unsorted values, negative values, close values, and 70-element inputs are included; equal-valued inputs are outside the defined transform and are not tested.
- **P044:** Bases are 2 through 9, `x` is nonnegative, and zero is explicitly tested for every base with required result `'0'`. Negative inputs are not tested.
- **P045:** Side and height are finite, nonnegative integers or floats, including zero and small/large magnitudes. The area is compared with absolute tolerance 1e-6.
- **P049:** `n` is nonnegative and both arguments extend through 1,050,000. Tests include `p = 1`, even and composite moduli, and large exponents. Fast exponentiation is not required; any implementation finishing each case in four seconds is accepted.
- **P051:** Only ASCII `aeiouAEIOU` are removed. In particular `y` and `Y` remain. Tabs, newlines, carriage returns, accented characters, and Chinese characters remain unchanged.
- **P068:** Empty input and arrays with no even values return `[]`; zero is even, and the first occurrence wins a value tie. Inputs contain nonnegative integers, including large values and repeated values.
- **P079:** Nonnegative integers through about 1e31 are tested. Zero returns exactly `'db0db'`.
- **P087:** Inputs are ragged grids of at most 8 by 14. Coordinates are `(row, column)` tuples ordered by row ascending and column descending within each row. Lists in place of coordinate tuples fail. Empty rows, absent values, negative integers, and duplicates are included.
- **P091:** Split at `.`, `?`, and `!`, strip surrounding whitespace, and count exactly sentences beginning with capital `I` followed by U+0020. Bare `I` and lowercase `i ` do not count. Leading whitespace and a sentence immediately following a delimiter are tested; `I,` and `I'm` are not.
- **P097:** Unit digits are decimal digits after ignoring sign (`abs(value) % 10`). Negative inputs are tested heavily, with magnitudes through about 1e10.
- **P108:** For a negative integer, only its first decimal digit is negative. Zero does not count. Tests include negative signed-digit boundaries, empty input, and integers around 1e85.
- **P117:** Words are separated by spaces; only ASCII `aeiouAEIOU` are vowels, so `y`/`Y` are consonants. `n = 0` is tested and selects words with no consonants. Empty input, repeated spaces, uppercase letters, and counts larger than any word are included.
- **P122:** An integer has at most two digits exactly when `-99 <= value <= 99`; the sign is not a digit. Negative two-digit values in the first `k` positions are tested repeatedly.
- **P129:** Tests use the stated permutation grids with N from 2 through 5 and `k` from 1 through 25. Revisiting cells is allowed. The expected path is computed lexicographically; brute-force enumeration of all paths can exceed the four-second case limit.
- **P140:** Runs of one or two U+0020 spaces become the same number of underscores, and longer runs become one hyphen. All other characters, including tabs, newlines, carriage returns, and Chinese text, remain unchanged.
- **P142:** Multiples of 3 take precedence over multiples of 4; index zero is therefore squared. Python integer arithmetic is expected. Values near 3e9 and indices through 69 make lossy float accumulation fail, although a numerically equal result such as `6.0` for `6` passes.
- **P148:** Exact-case valid planet names are tested in every ordered pair, including identical and adjacent planets. Invalid names such as `Pluto`, empty strings, and misspellings return `()`. Lowercase and whitespace-padded names are not tested. The result must compare equal to a tuple, so a list fails.
- **P150:** Every `n <= 1`, including tested values down to -101, returns `y`; 2 and other primes return `x`, and composites return `y`. Tests extend through 7921 and include 2047 (`23 * 89`), which distinguishes correct trial division from an implementation that only checks divisors below 23. Trial division is acceptable within the per-input limit.
