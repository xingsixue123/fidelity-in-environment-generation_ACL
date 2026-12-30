# Grader decisions

## Runtime and safety

- `verifier.py` is self-contained and uses only the Python standard library.
- For every `verify(task_id, code)` call, the submission is compiled and executed in a fresh `sys.executable -I -B` subprocess. The child runs in a temporary directory, has `PYTHONPATH` removed, and its normal stdout/stderr are discarded.
- Test calls and expected values are passed to the child as JSON. The child writes a compact JSON outcome file, so submission prints cannot corrupt grading.
- A submission gets one 10-second budget for loading and all of its calls. On timeout the entire child process group is killed. A load error, missing function, exception, timeout, or any incorrect result produces `FAIL`.
- `verify` itself catches all exceptions, including unknown task ids and non-string inputs, and returns `FAIL` rather than raising.
- Outputs are compared using exact Python types and values. Lists, tuples, and their nested entries must match the stated return type; in particular, a tuple is not accepted for a list result and vice versa. Numeric values are compared exactly (no floating tolerance), matching the examples.
- Tests stay within each statement's stated input domain. Where a statement has an internal inconsistency, the explicit behavior in the prose/examples is preferred.

## Task-specific inputs and choices

- **P001 (`separate_paren_groups`)**: tests empty/all-space input, adjacent groups, nested groups, repeated groups, and leading/trailing/internal spaces. Only balanced parentheses and spaces are tested.
- **P003 (`below_zero`)**: tests empty lists, zero balances, an immediate withdrawal, and a crossing that occurs after positive operations. Inputs are integer lists.
- **P021 (`rescale_to_unit`)**: tests lists of at least two floats in ascending, descending, fractional, and mixed-sign order. Constant lists are not tested because min = max makes the stated linear transform undefined.
- **P044 (`change_base`)**: tests zero, one, multi-digit conversions, large values, and bases 2, 3, and 9. `x` is non-negative and `base` is in the valid range 2–9.
- **P045 (`triangle_area`)**: tests integer and floating-point sides/heights, zero, and negative values. The expected product is exact; no rounding is applied.
- **P049 (`modp`)**: tests modular identities, `p = 1`, `p = 2`, odd moduli, and a 10,000-bit exponent to catch repeated full-power computation. The mathematical result is `pow(2, n, p)` for positive moduli.
- **P051 (`remove_vowels`)**: tests empty text, embedded newline, uppercase/lowercase vowels, text with no vowels, and `y`. Only the letters `a/e/i/o/u` are vowels; `y` is retained.
- **P068 (`pluck`)**: tests empty input, duplicate smallest even values, no even values, the documented value 10000, and a 10,000-element list. The explicit empty-list behavior is tested despite the contradictory length constraint.
- **P079 (`decimal_to_binary`)**: tests zero, one, powers/boundaries of two, and `10**18`. The expected form is `db` + ordinary binary digits without zero padding + `db`.
- **P087 (`get_row`)**: tests empty input, ragged rows, missing values, duplicate values in a row, and row-major order with descending column order.
- **P091 (`is_bored`)**: tests sentences separated by `.`, `?`, and `!`; leading spaces; multiple boredoms; a bare `I`; and words beginning with `I`. A boredom must start with the standalone word `I`, so bare `I` and `It ...` are not counted.
- **P097 (`multiply`)**: tests positive, negative, zero, trailing-zero, and multi-digit inputs. Unit digits are taken from magnitude, so the product is always non-negative.
- **P108 (`count_nums`)**: tests empty input, zero, negatives whose signed digit sum is positive, zero, or negative. For a negative number, only its first digit is negated.
- **P117 (`select_words`)**: tests documented examples, empty string, zero consonants, uppercase letters, all-consonant words, and multiple consecutive spaces. Words are obtained by whitespace splitting, so empty tokens are not words.
- **P122 (`add_elements`)**: tests the documented example, negative two- and three-digit values, `k = 1`, full-array scans, and a 100-element list. Eligibility is `abs(value) < 100`.
- **P129 (`minPath`)**: tests both documented grids, grids where the smallest neighbor is not unique in later steps, repeated short paths, `k` values up to 8, and a 4×4 permutation grid. Every grid contains each integer from 1 through N² exactly once.
- **P140 (`fix_spaces`)**: tests no spaces, one/two/three/four consecutive spaces, multiple runs, and leading/trailing spaces. Exactly two spaces become two underscores; runs of three or more become one hyphen.
- **P142 (`sum_squares`)**: tests empty input, negatives, and a 12-element list so indices 0, 3, 4, 6, 8, and 9 are all exercised. Index 0 follows the multiple-of-3 rule and is squared.
- **P148 (`bf`)**: tests both planet orders, adjacent and distant endpoints, identical planet names, and invalid planet names. Returned planets are strictly between the two orbits and sorted from the Sun outward.
- **P150 (`x_or_y`)**: tests negative integers, 0, 1, small primes/composites, and 7919. Values below 2 are non-prime, so `y` is returned.
