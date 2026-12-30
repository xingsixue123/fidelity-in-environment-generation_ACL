# Grading decisions

## Harness

Each submission is compiled and executed only in a fresh `sys.executable -I -S` subprocess. The parent enforces a 10-second wall-clock timeout and kills the subprocess group on expiry. The worker has a 5-second CPU limit and a 512 MiB address-space limit. Submission standard output and error are discarded; only the worker's final status is parsed. Any exception, exit, timeout, malformed result, missing callable, or result mismatch returns `FAIL`.

Results are compared exactly, including the returned container/scalar type. The exception is `median`, where an `int` or `float` with the correct numeric value is accepted. Inputs are freshly constructed for the worker, and input mutation is not independently graded. The tests cover the stated domains; behavior on invalid inputs is not required.

## Tasks

- **P015:** Nonnegative integers are tested, including 0, every value through 100, and larger cases. Exact spacing and inclusivity are required.
- **P019:** Valid strings containing the ten English numeral names are tested, including the empty string, duplicates, ties, and reverse order. Sorting is numeric rather than lexical, and output uses single spaces.
- **P028:** Lists of strings are tested, including empty lists/strings, Unicode, and a longer list. The result is their concatenation without separators.
- **P035:** Nonempty numeric lists are tested, including negative values, floats, duplicates, and large integers. The maximum value is required; empty-list behavior is unspecified and not tested.
- **P043:** Integer lists are tested for a pair at distinct indices. `[0, 0]` is true, while a single zero is false. Exhaustive pair-based expected results cover signs, duplicates, and empty/singleton lists.
- **P047:** Nonempty numeric lists are tested. Odd-length medians are middle elements; even-length medians are means of the two middle elements. Empty-list behavior is not tested.
- **P053:** Integer addition is tested with positive, negative, zero, and very large operands.
- **P055:** Standard indexing `fib(0) == 0`, `fib(1) == 1` is used. Every input through 150 plus selected values through 300 is tested, which also rejects inefficient exponential recursion within the time limit.
- **P064:** Matching is ASCII case-insensitive for `a e i o u`; `y` counts only as the final character, including a sole `y`. Empty, uppercase, repeated-`y`, and nonterminal-`y` cases are included.
- **P075:** Every integer from -20 through 99 is tested. A true value must have exactly three prime factors counted with multiplicity; primes need not be distinct. Values below 2 are false.
- **P077:** Signed integers are tested over a broad small range and around every signed cube with magnitude through 1,000,000. Zero and negative cubes count as cubes.
- **P095:** Nonempty dictionaries must have all string keys satisfying Python's `islower()` or all satisfying `isupper()`. Empty dictionaries, mixed case, title case, uncased-only keys, and non-string keys are false.
- **P107:** Every allowed `n` from 1 through 1000 is tested. The returned value must be an `(even_count, odd_count)` tuple for positive decimal palindromes through `n` inclusive.
- **P111:** Lowercase space-separated letters are tested for maximum frequency, with all ties returned. Whitespace-only and empty inputs return `{}`.
- **P116:** The prose restricts inputs to nonnegative integers, so the contradictory negative-integer doctest is not used as an output requirement. Sort keys are binary one-count and then decimal value. Empty, duplicate, tied, zero, and larger arrays are tested.
- **P121:** Even positions mean zero-based indices 0, 2, 4, and so on. Only odd values at those positions contribute; negative odd integers are included.
- **P125:** Whitespace splitting has priority over comma splitting. Whitespace uses `str.split()` semantics for spaces, tabs, CR, and LF. Without either separator, the result counts lowercase ASCII letters at odd zero-based alphabet positions. Empty comma-separated fields are preserved.
- **P131:** Every positive integer through 2000 plus larger digit patterns is tested. Zero digits are even and skipped; the result is zero only when no odd digit exists.
- **P132:** Every bracket string of length 0 through 12 is exhaustively tested, plus all doctests. A qualifying balanced scan must start at `[` and reach depth at least two before returning to zero; the whole input need not be balanced. This follows the interpretation demonstrated by `[[]][[` and the supplied reference implementation.
- **P160:** Python operator precedence and associativity are required for `+`, `-`, `*`, `//`, and `**`. One-operator cross-products and multi-operator expressions cover floor division, left associativity, right-associative powers, and precedence. Test expressions avoid zero divisors and unreasonably large exponentiation; results may be negative.
