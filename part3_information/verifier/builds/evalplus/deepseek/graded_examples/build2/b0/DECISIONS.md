# Verifier decisions

## Execution model

- `verify(task_id, code)` never executes submitted code in the grader process. It writes the source, test cases,
  and a small runner to a temporary directory and starts a fresh `sys.executable` subprocess in a new process group.
- Submitted stdout and stderr are discarded. The subprocess reports only PASS/FAIL through a result file.
- A missing/non-callable function, syntax/load error, `SystemExit`, any exception, or any timeout is a FAIL.
- Loading gets a 2 second alarm, each function call has a 0.75 second alarm, the child has a 5.2 second overall case
  deadline, and the parent kills the entire process group after 8 seconds. This bounds one `verify` call even if
  submitted code hangs or ignores signals.
- The runner loads the program once, then calls the requested function with fresh test arguments. Imports, helper
  functions, and other top-level code are allowed. Top-level code is executed with `__name__ == "__submission__"`.

## Comparison rules

- Lists must be lists, tuples must be tuples, strings must be strings, booleans must be booleans, and integer-valued
  answers must be integers. This catches type-changing mistakes such as returning `0` instead of `"0"`.
- Floating-point answers (including floats nested in lists) are compared with `math.isclose`, using both relative and
  absolute tolerance `1e-12`. This accepts harmless operation-order differences but rejects meaningful rounding.
- All tests are fixed and deterministic. A task passes only when every test passes; evaluation stops at the first
  failing call. Case counts range from 22 to 68 per task and include examples, boundary cases, and seeded random cases.

## Task-specific test domains

- **P001 `separate_paren_groups`**: balanced concatenations of parenthesized groups, with and without arbitrary literal
  spaces, including the empty input. Space removal and depth-based group separation are the oracle.
- **P003 `below_zero`**: integer lists of length 0 through 20 and boundary/random values. The answer is whether any
  non-empty prefix sum is negative.
- **P021 `rescale_to_unit`**: lists of at least two distinct floats/numbers, including negatives and uneven spacings.
  The affine result `(x - min) / (max - min)` is used. All-equal lists are excluded because the requested transform is
  undefined when max equals min.
- **P044 `change_base`**: non-negative `x` and bases 2 through 9 (the statement specifies base numbers below 10).
  Zero must return `"0"`, not `0`.
- **P045 `triangle_area`**: positive integer and floating side/height values. The expected value is `0.5 * a * h`.
- **P049 `modp`**: `n >= 0` and `p >= 1`, including `p = 1`, `p = 2`, zero exponents, and large exponents. The exact
  result is `pow(2, n, p)`.
- **P051 `remove_vowels`**: arbitrary ASCII strings, including empty strings, newlines, punctuation, digits, and mixed
  case. Only `a`, `e`, `i`, `o`, and `u` in either case are removed; `y` is retained.
- **P068 `pluck`**: empty and non-empty lists of non-negative integers, duplicates, zero, and values above 1000. The
  result is the first occurrence of the minimum even value as `[value, index]`, or `[]` if none exists.
- **P079 `decimal_to_binary`**: non-negative integers, including zero and large values. Output is `"db" + binary + "db"`
  with no leading zeroes beyond the representation of zero itself. Negative decimals are excluded as an undefined
  extension of the stated decimal-to-binary format.
- **P087 `get_row`**: empty, rectangular, and ragged nested lists, including empty rows, negatives, duplicates, and no
  matches. Rows are ascending and columns within each row are descending.
- **P091 `is_bored`**: text split on any of `.`, `?`, and `!`. Following the supplied accepted/rejected examples, a
  sentence counts only when its stripped text starts with the literal prefix `"I "`; a sentence consisting only of `"I"`
  does not count.
- **P097 `multiply`**: positive, negative, and zero integers. The unit digit is the last decimal digit of the absolute
  value, so `multiply(-6, -9) == 54` and `multiply(14, -15) == 20`.
- **P108 `count_nums`**: positive, negative, and zero integers. For negatives the first digit alone has a negative sign;
  for example, `-123` contributes `-1 + 2 + 3`. Zero has digit sum zero.
- **P117 `select_words`**: strings made only of ASCII letters and spaces, with empty input and `n >= 0` included.
  Words are produced by whitespace splitting; vowels are case-insensitive `aeiou`, and `y` is a consonant.
- **P122 `add_elements`**: non-empty integer arrays and `1 <= k <= len(arr)`, including negative values and the
  `+/-99`/`+/-100` boundaries. An element qualifies when `abs(value) < 100`, then the first `k` elements are considered.
- **P129 `minPath`**: square grids of sizes 2 through 5 containing a random permutation of `1..N*N`, and positive path
  lengths including lengths greater than the number of cells. The oracle greedily starts at value 1 and repeatedly takes
  the smallest-valued orthogonal neighbor; revisits are allowed, which makes this greedy choice exact for the
  lexicographic objective.
- **P140 `fix_spaces`**: empty strings, leading/trailing spaces, and space runs of every small length. A run of one or two
  spaces becomes underscores; a run of three or more spaces becomes one hyphen.
- **P142 `sum_squares`**: empty lists and arbitrary integer lists. Index multiples of 3 are squared, index multiples of 4
  (but not 3) are cubed, and all other entries are added unchanged.
- **P148 `bf`**: every ordered pair of the eight correctly spelled planet names, including identical pairs, plus invalid
  and wrong-case names. Invalid names, and identical valid names, return `()`; otherwise the strictly intermediate planets
  are returned in solar order as a tuple.
- **P150 `x_or_y`**: integers including negatives, 0, 1, primes, and composites. Negative, zero, and one are not prime;
  otherwise the function returns `x` exactly when `n` is prime, and `y` exactly when it is not.

## Rationale for ambiguous cases

- The supplied graded examples are treated as authoritative. In particular, `is_bored("I") == 0` and negative unit
  digits in `multiply` follow the reference behavior shown there rather than a broader rewrite of the prose.
- Inputs on which the prose does not define an answer (for example base 1 or all-equal rescaling lists) are not tested.
- Test values are modest in size so that any correct, non-pathological implementation finishes well inside the limits;
  the limits primarily protect against infinite loops and grossly exponential approaches.
