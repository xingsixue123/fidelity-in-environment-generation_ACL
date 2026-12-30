# Grading decisions

## Harness

Each `verify` call generates deterministic tests (a fixed seed per task), then executes the entire submission once in a fresh `sys.executable -I` subprocess. Submission output is discarded. The child has a 512 MiB address-space limit, a 10-second CPU limit, and a 12-second wall-clock timeout; timeout kills its process group. Missing functions, syntax errors, exceptions, early exits, wrong result types, and timeouts all produce `FAIL`. A result file written only after all tests pass prevents an early zero exit from being accepted. `verify` catches all failures and returns only `PASS` or `FAIL`.

Tests combine statement examples, hand-picked boundaries, small exhaustive domains, and seeded randomized cases. Inputs are reconstructed independently for every case. Lists and tuples must have the specified container types; strings and booleans must match exactly. Integer results accept integer implementations but not booleans. Triangle areas and rescaling entries accept finite real numbers with relative and absolute tolerance `1e-9`; other numeric results are exact.

## Per-task domains and expected behavior

- **P001:** Input contains only spaces and balanced, non-nested top-level parenthesis groups; it may be empty. Spaces are ignored everywhere, and each balanced top-level group is returned in order without spaces.
- **P003:** Operations are arbitrary integers, including an empty list. Running balance starts at zero; only a strictly negative intermediate balance counts.
- **P021:** Inputs are finite numeric lists of length at least two with at least two distinct values. Equal endpoints are preserved by the affine transform `(x-min)/(max-min)`. Constant lists are excluded because the requested endpoint mapping is undefined.
- **P044:** `x` is a positive integer and `base` is an integer from 2 through 9. The result has no prefix or leading zeroes. Zero, negative values, and unsupported bases are not tested because their representation is not specified.
- **P045:** Side and height are finite nonnegative integers or floats, including zero. Expected area is `a*h/2`, with numeric rather than string output.
- **P049:** `n >= 0` and `p >= 2` are integers; `p` need not be prime. Expected value is `pow(2,n,p)`. Large exponents ensure that answers do not construct the unreduced power.
- **P051:** Arbitrary strings are allowed. Exactly `a,e,i,o,u` in either case are removed; all other characters, including `y`, whitespace, digits, and punctuation, remain in order.
- **P068:** Arrays contain nonnegative integers and may be empty despite the conflicting length constraint in the statement. The result is `[value, first_index]` for the minimum even value, or `[]`; zero is even. A 10,000-element case is included.
- **P079:** Decimal inputs are nonnegative integers, including zero and large values. Expected output is `db` followed by ordinary binary without leading zeroes, then `db`; zero maps to `db0db`.
- **P087:** Rows are independent integer lists and may be empty or ragged. Every equal value is reported. Rows ascend, while matching column indices within each row descend; coordinates must be tuples inside a list.
- **P091:** Sentences split at every `.`, `?`, or `!`, whether or not whitespace follows. Leading whitespace is ignored, and a boredom's first whitespace-delimited word must be exactly capital `I`; a one-word `I` sentence counts, while `I'm`, `Iris`, and lowercase `i` do not. A final sentence needs no delimiter.
- **P097:** Inputs are arbitrary integers, including negatives and zero. Unit digits are obtained from absolute values and multiplied.
- **P108:** Inputs are integer lists. For a negative number, only its leading digit is negated, as illustrated by `-123 -> -1+2+3`; zero does not count. Empty lists and large integers are covered.
- **P117:** Text contains letters and spaces, with arbitrary spacing and case; `n` is a nonnegative integer. Words split on whitespace. Only `a,e,i,o,u` are vowels, so `y` is a consonant. Zero-consonant words and the empty string are covered.
- **P122:** `1 <= k <= len(arr)` and entries are arbitrary integers. Only the first `k` entries are considered. “At most two digits” means `-99 <= value <= 99`: a minus sign is not a digit.
- **P129:** Grids are square permutations of `1..N*N`, with `N >= 2`; `k` is positive and revisits are allowed. A memoized dynamic program compares complete value sequences lexicographically over all starts and edge-neighbor moves. Tests include every 2x2 grid for lengths 1–7 and seeded grids through 6x6 with lengths through 12.
- **P140:** A run of one or two ordinary spaces becomes the same number of underscores; a run of three or more becomes one hyphen. Other whitespace and all non-space characters are unchanged, including runs at either end.
- **P142:** Integer lists may be empty and contain negatives. At indices divisible by 3, square the entry (including index 0 and indices also divisible by 4); otherwise at indices divisible by 4, cube it; otherwise leave it unchanged.
- **P148:** Only the eight exact, case-sensitive planet names are valid. For either argument order, return the strictly intervening planets in increasing solar proximity as a tuple. Identical or invalid names produce `()`.
- **P150:** `n` is an arbitrary integer; values below 2 are nonprime. Primality is exact, with tests for even numbers, squares, negatives, and larger primes/composites. The original `x` or `y` value is returned without conversion.
