# Grader decisions

## Execution

- Every `verify` call runs one fresh subprocess with `sys.executable`; submitted source is compiled and executed only inside that child.
- The child gets an empty working directory, `stdin` from `/dev/null`, and stdout/stderr to `/dev/null`. A result is written to a separate file.
- The wall-clock limit is 6 seconds. On timeout the child process group is killed and the call is `FAIL`.
- Missing or non-callable functions, syntax errors, import/load errors, exceptions, process crashes, and invalid `task_id` values are `FAIL`. All grader-side exceptions are also converted to `FAIL`.
- Output is compared structurally. Counts, strings, booleans, integer results, and sequence lengths/order must match. Coordinate results must be tuples. A float is accepted when `math.isclose` succeeds with relative tolerance `1e-9`; absolute tolerance is `1e-12` generally and `1e-9` for `P021` and `P045`.
- NumPy scalar/array results are normalized to ordinary Python values when NumPy is available.
- Inputs outside the stated domain are not tested. Deterministic pseudo-random cases supplement the examples and boundary cases.

## Per-task choices

- `P001 separate_paren_groups`: Valid inputs are sequences of balanced groups that are not nested in each other, optionally containing spaces. Spaces are ignored; groups are returned in input order without spaces. The empty/space-only case returns `[]`.
- `P003 below_zero`: Tests lists of integers, including empty lists, exact zero balances, and balances crossing below zero after a later operation. It returns a boolean for whether the running balance ever becomes negative.
- `P021 rescale_to_unit`: Inputs have at least two elements and at least two distinct values, so the transformation is defined. The expected value is `(x - min) / (max - min)`. Rounding to a fixed number of decimal places is rejected.
- `P044 change_base`: Tests non-negative integers and bases `2` through `9` (the statement says bases are less than `10`). Results are strings, including `"0"` for zero and `"1"` for one.
- `P045 triangle_area`: Tests non-negative numeric side lengths/heights. The result is `0.5 * a * h`; rounding is rejected.
- `P049 modp`: Tests non-negative exponents and moduli `p >= 1`, including `p = 1`, `p = 2`, `n = 0`, and very large `n` where repeated looping would be impractical. Expected results use modular exponentiation.
- `P051 remove_vowels`: Removes exactly `a`, `e`, `i`, `o`, `u` in either case. `y` is not treated as a vowel. Other characters, including whitespace and punctuation, are preserved.
- `P068 pluck`: Accepts a list of non-negative integers, including the empty list and values such as `0` and `10000`. Returns `[smallest_even_value, first_index]`, or `[]` when no even value exists.
- `P079 decimal_to_binary`: Tests non-negative integers. The result is `"db" + bin(x)[2:] + "db"`, with no zero padding; zero is `"db0db"`.
- `P087 get_row`: Accepts a ragged nested list and an integer target. Returns `(row, column)` tuples ordered by ascending row and, within a row, descending column. Empty rows are allowed.
- `P091 is_bored`: Sentences are split at any of `.`, `?`, or `!`. After leading/trailing whitespace is stripped, a sentence counts only when it starts with the literal prefix `"I "`. Consistent with the reference example, the string `"I"` alone does not count.
- `P097 multiply`: Accepts any integers, including negatives and zero. It returns the product of the magnitudes of the final decimal digits, e.g. unit digit `5` for `-15`.
- `P108 count_nums`: A number's digit sum is signed on only its first digit for negatives, such as `-123 -> -1 + 2 + 3`. Tests include zeros, positive numbers, negatives, and mixed lists.
- `P117 select_words`: Accepts letters and spaces and natural `n >= 0`. Words are separated by arbitrary runs of whitespace; empty words from repeated spaces are ignored. Consonant counting is case-insensitive and excludes `a`, `e`, `i`, `o`, `u`; `y` is a consonant.
- `P122 add_elements`: Valid inputs have a non-empty array and `1 <= k <= len(arr)`. An element qualifies when its absolute value is below `100` (at most two decimal digits after ignoring a minus sign). Only the first `k` elements are considered.
- `P129 minPath`: Grids are `N x N` permutations of `1..N*N` with `N >= 2`; `k` is positive and revisiting cells is allowed. The minimum walk starts at `1` and greedily takes the smallest adjacent value. Because revisiting is allowed, this greedy continuation is lexicographically minimal. Expected paths were also cross-checked by exhaustive search on small grids.
- `P140 fix_spaces`: Each run of one or two spaces becomes that many underscores. A run of three or more spaces becomes one hyphen. Leading, trailing, multiple, and empty runs of spaces are tested.
- `P142 sum_squares`: Indexing is zero-based. An index divisible by `3` is squared; an index divisible by `4` but not by `3` is cubed; all other entries are unchanged. The returned value is the sum after those transformations.
- `P148 bf`: Planet names are case-sensitive members of the eight-planet solar-system list. The result is a tuple of planets strictly between the two arguments in solar order, independent of argument order. Same or invalid planets return `()`.
- `P150 x_or_y`: Primality follows the standard definition: integers below `2` are not prime. Returns `x` exactly when `n` is prime and `y` otherwise. Tests include negative numbers, `0`, `1`, even primes, odd composites, and larger primes.
