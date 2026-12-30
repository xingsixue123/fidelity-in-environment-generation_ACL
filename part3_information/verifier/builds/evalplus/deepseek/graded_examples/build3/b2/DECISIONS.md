# Grader decisions

## Execution model

- `verify(task_id, code)` returns `"PASS"` only when every test case for that
  task succeeds. Any load error, syntax error, missing/non-callable function,
  exception, timeout, unsupported return type, or unequal result yields
  `"FAIL"`. Unknown task ids and non-string arguments also yield `"FAIL"`.
- Submitted code is compiled and executed only in a child process launched as
  `sys.executable -I -c <runner>`. The child receives the source and the input
  arguments through stdin and writes encoded return values to a temporary file.
  The verifier process never calls `exec` or imports submitted code.
- The child's stdout and stderr are redirected to `/dev/null`, so submitted
  prints cannot interfere with grading. A first top-level execution limit of
  3 seconds is applied; each function call also gets 3 seconds. The whole child
  process has a 12 second hard cap and is killed as a process group if needed.
- Results are transported as tagged JSON values so lists, tuples, dictionaries,
  strings, booleans, integers, floats, and `None` retain their Python types.
  Comparison uses Python `==` with tuple/list type distinctions preserved.
  Dictionary insertion order does not matter. Exceptions during comparison are
  treated as a mismatch.
- Tests are deterministic fixed inputs, including the relevant boundaries and
  the behaviors demonstrated by the provided graded examples. No network,
  third-party package, random source, or external data is used.

## Per-task decisions

### P015 `string_sequence`

- Input: a non-negative integer `n`.
- Tests cover `n = 0` through small values and larger values through 200.
- Expected output is exactly `"0 1 ... n"` with one ASCII space between values
  and no leading or trailing space.

### P019 `sort_numbers`

- Input: a string of the number words `zero` through `nine`, separated by
  spaces. The empty string is accepted and maps to the empty string.
- Duplicate words are preserved; sorting is numeric by the word value, not
  lexical and not deduplicated.
- Tests include duplicates, all ten words in reverse order, single-word input,
  and the empty string.

### P028 `concatenate`

- Input: a list of strings, including the empty list and empty strings.
- Expected output is exactly the concatenation in list order. Lists containing
  duplicate strings and longer strings are tested.

### P035 `max_element`

- Input: a non-empty list of numbers. Empty input is not tested because the
  problem does not define a maximum for it.
- Positive values, all-negative lists, zero, duplicates, mixed-sign values, a
  33-element list, and a 101-element list are tested.
- Expected output is the mathematical maximum. This intentionally rejects
  implementations that initialize the answer to zero and mishandle negatives.

### P043 `pairs_sum_to_zero`

- Input: a list of integers, plus the empty string as an observed reference
  edge case. `pairs_sum_to_zero("")` is expected to be `False` because it has no
  two distinct elements.
- Two zeroes at different indices count as a valid pair. A single zero does not.
- Tests include empty input, singletons, `[0, 0]`, mixed signs, duplicates, and a
  larger range of positive and negative integers.

### P047 `median`

- Input: a non-empty list of numbers.
- The expected result is the middle value for odd-length input and the average
  of the two middle values for even-length input. Unsorted, duplicate,
  negative, and zero-containing lists are tested.
- The task docstring's example `median([-10, 4, 6, 1000, 10, 20]) == 15.0` is
  arithmetically inconsistent with the stated definition; the provided graded
  reference expects `8.0`, so mathematical median semantics are used.

### P053 `add`

- Input: two integers. Positive, zero, negative, and large integers are tested.
- Expected output is exactly `x + y`.

### P055 `fib`

- Input: a non-negative integer `n`, with the convention `fib(0) == 0` and
  `fib(1) == 1`.
- Values through `fib(100)` are checked. This also rejects exponential naive
  recursion through timing out on the larger cases.

### P064 `vowels_count`

- Input: a word represented as a string, including the empty string.
- Counting is case-insensitive for `a`, `e`, `i`, `o`, and `u`. A final `y` or
  `Y` is also counted, but a non-final `y` is not.
- Tests include empty input, mixed case, lone `y`, multiple trailing letters,
  and strings with no vowels.

### P075 `is_multiply_prime`

- Input: an integer less than 100, including zero and negative values as shown by
  the graded reference.
- The expected result is true exactly when the positive factorization of `a`
  contains exactly three prime factors counted with multiplicity. Negative
  values, 0, and 1 are false.
- Tests include repeated factors such as `8 = 2*2*2`, three distinct factors,
  four-factor values, values with one or two factors, and negative inputs.

### P077 `iscube`

- Input: any integer, including zero, negatives, and very large magnitudes.
- Expected result is true exactly when `a` is `k ** 3` for some integer `k`.
- Tests include positive and negative perfect cubes, ordinary non-cubes, and
  huge perfect/non-perfect cubes. The large cases reject linear search and
  floating-point cube-root shortcuts that are inaccurate at large magnitudes.

### P095 `check_dict_case`

- Input: a dictionary. Values are ignored; only keys matter.
- The empty dictionary is false. Every key must be a string and all keys must
  be either lower-case or upper-case (one case consistently).
- Case is tested with Python's `str.islower()` / `str.isupper()`. Therefore keys
  without cased letters, such as `"5"`, `"123"`, or punctuation-only keys, are
  not accepted as either lower or upper case. Mixed case and non-string keys
  are false.

### P107 `even_odd_palindrome`

- Input: an integer `n` with `1 <= n <= 1000`.
- Palindromes are determined from the ordinary decimal representation of each
  integer in `1..n`, inclusive. Evenness is the numeric parity of the integer,
  not the number of decimal digits.
- The result must be the tuple `(even_count, odd_count)` with that order.
  Boundaries such as 1, 9, 10, 11, 99, 100, 999, and 1000 are tested.

### P111 `histogram`

- Input: a string of lower-case letters separated by whitespace, including the
  empty string.
- Splitting uses ordinary whitespace semantics (`.split()`), so repeated,
  leading, and trailing spaces collapse and do not create empty-letter keys.
- The result contains all letters tied for the maximum count, with their full
  counts. Empty input returns `{}`.

### P116 `sort_array`

- The statement says non-negative integers, but the provided graded examples and
  expected values include negative integers. To match the reference, negatives
  are tested.
- Expected order is sorted by `(bin(x).count("1"), x)`. Thus ties are broken by
  the decimal value, including for negative values, exactly as the passing
  reference submission does.
- The docstring examples that show ordinary ascending order for
  `[1, 5, 2, 3, 4]` and `[1, 0, 2, 3, 4]` conflict with the stated bit-count
  rule and the graded reference; the bit-count rule is used.

### P121 `solution`

- Input: a non-empty list of integers. List positions are zero-based.
- Expected output is the sum of values that are both odd and at an even index
  (indices 0, 2, 4, ...). Negative odd values are included.

### P125 `split_words`

- Input: a string. If it contains an ASCII space, the expected result is
  `text.split()`, which collapses repeated whitespace and drops leading/trailing
  spaces. This matches the observed reference failure for multiple spaces.
- Otherwise, if it contains a comma, split on commas and preserve empty fields.
- Otherwise, return the number of lower-case letters whose zero-based alphabet
  position is odd (`b`, `d`, `f`, ...). Empty input therefore returns 0.
- Tests use ordinary spaces rather than tabs/newlines, matching the observed
  reference behavior.

### P131 `digits`

- Input: a positive integer.
- Expected output is the product of all odd decimal digits, or 0 when there is
  no odd digit. Even digits (including zero) are ignored when at least one odd
  digit exists.
- Tests include all-even numbers, zeros mixed with odd digits, repeated odd
  digits, and longer integers.

### P132 `is_nested`

- Input: a string consisting only of `[` and `]` characters.
- The provided reference treats the wording "valid subsequence" as a contiguous
  balanced substring. In particular, it expects `is_nested("[][][]") == False`
  even though a non-contiguous `[ [ ] ]` subsequence exists. The grader follows
  that observed behavior: return true iff some contiguous substring is a valid
  balanced bracket sequence with maximum nesting depth at least two.
- The tests include every example in the statement, additional clearly nested
  and flat balanced strings, empty/single-character strings, and unbalanced
  strings where the intended answer is unambiguous.

### P160 `do_algebra`

- Input: a non-empty operator list and an operand list of non-negative integers,
  with exactly one fewer operator than operand and at least two operands.
- The expression is evaluated using Python's normal precedence and
  associativity: `**` binds tightest and is right-associative; `*` and `//` bind
  next and are left-associative; `+` and `-` bind last and are left-associative.
  `//` is floor division. Tests avoid division by zero.
- Cases cover each operator, precedence mixtures, right-associative powers,
  left-associative floor divisions, and intermediate negative values. The
  Python-defined `0 ** 0 == 1` behavior is also used.
