# Grading decisions

## Harness

Each call runs the complete submission in a fresh `sys.executable -I` subprocess. The parent has an eight-second wall-clock timeout; the worker also has a six-second CPU limit and a 1 GiB address-space limit. Output is discarded, and a timed-out process group is killed. Missing functions, import-time failures, syntax errors, exceptions, crashes, and timeouts all return `FAIL`. Unknown task ids and non-string arguments also return `FAIL`.

Tests are deterministic and include examples, edge cases, and additional generated cases. Expected values are computed independently in the parent before submission code runs. Lists and tuples must have the requested container type. Booleans are checked as booleans rather than as integers. Other integral results may use an integral type, and numeric area/rescaling results use `math.isclose` with relative and absolute tolerances of `1e-9`; other values require exact equality. Printing is allowed. No behavior outside the domains below is used to accept or reject a submission.

## Tasks

- **P001:** Inputs contain zero or more balanced, non-overlapping parenthesis groups and spaces. All spaces are removed, nesting is retained, and empty input returns `[]`.
- **P003:** Inputs are lists of integers, including empty lists and zero operations. Every prefix after an operation is checked; a zero balance is not below zero, and later recovery does not erase an earlier negative balance.
- **P021:** Inputs are finite numeric lists of length at least two. Expected values use `(value-min)/(max-min)`. Following the supplied reference, a constant list maps to all `0.0`. Negative values, duplicates, integers, and floating-point offsets are included.
- **P044:** The tested domain is nonnegative integer `x` and integer bases 2 through 9. Zero converts to `"0"`; no prefix or padding is allowed. Invalid bases and negative inputs are not graded.
- **P045:** Nonnegative finite integer or floating-point side lengths and heights are tested, including zero. The result is `a*h/2`, with floating-point tolerance.
- **P049:** The domain is integer `n >= 0` and positive integer `p`. The expected operation is `pow(2, n, p)`, including `p == 1`, `n == 0`, large exponents, and large moduli.
- **P051:** Arbitrary strings are tested. Exactly ASCII `a e i o u` in either case are removed; whitespace, punctuation, digits, `y`, and non-ASCII letters are preserved.
- **P068:** Inputs are empty or nonempty lists of nonnegative integers, up to the stated 10,000 nodes. The smallest even value and its first index are required; odd-only and empty inputs return `[]`. Zero and duplicates are included.
- **P079:** The domain is nonnegative integers. The result is exactly `db`, the ordinary binary representation with no leading zeroes, then `db`; zero is `db0db`. Negative inputs are not graded.
- **P087:** Inputs are ragged nested lists of integers and an integer target, including empty rows and negative values. Every match is returned as a tuple coordinate, with rows ascending and columns descending within each row. No matches returns `[]`.
- **P091:** Sentences are split at every `.`, `?`, or `!`, then surrounding whitespace is stripped. Consistent with the supplied reference, a boredom starts with `I ` (case-sensitive); words such as `Ice` and contractions such as `I'm` do not count. A final sentence needs no delimiter.
- **P097:** Any integers, including negative values and zero, are tested. The expected product is `(abs(a) % 10) * (abs(b) % 10)`.
- **P108:** Any lists of integers are tested. For a negative number only its leading digit is negated; zero has digit sum zero. Strictly positive signed digit sums count.
- **P117:** Inputs contain only letters and spaces, with nonnegative integer `n`. Words are whitespace-separated. ASCII vowels are excluded and all other letters, including `y`, count as consonants case-insensitively. Original word spelling and order are retained.
- **P122:** Inputs satisfy the stated nonempty-list and `1 <= k <= len(arr)` constraints. Only the first `k` entries are considered, and values from `-99` through `99` inclusive have at most two digits.
- **P129:** Inputs are square permutations of `1..N*N` with `N >= 2`, and positive integer `k`. Revisiting cells is allowed and `k` counts cells. Expected paths are computed by dynamic programming over position and remaining length, so tests cover long paths and revisits rather than only the examples.
- **P140:** Arbitrary strings are tested. Runs of one or two literal spaces become that many underscores; every longer run becomes one hyphen. All non-space characters, including tabs and newlines, are unchanged.
- **P142:** Any lists of integers are tested. Indices divisible by 3 are squared, other indices divisible by 4 are cubed, and all other entries are unchanged. Index 0 is squared, and index 12 uses the square rule.
- **P148:** All 64 ordered pairs of the eight case-sensitive planet names are tested, plus invalid names. The result is a tuple in Sun proximity order, excluding both endpoints; identical or invalid endpoints return `()`.
- **P150:** Integer `n` values include negatives, 0, 1, small primes and composites, pseudoprimes, perfect squares, and larger primes. Primality has its standard definition (`n >= 2` with no nontrivial divisor). Distinct integer, string, list, and `None` payloads check that the selected `x` or `y` value itself is returned.
