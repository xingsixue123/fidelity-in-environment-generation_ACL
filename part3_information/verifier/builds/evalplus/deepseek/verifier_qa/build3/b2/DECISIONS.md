# Hidden grader decisions

## Harness

- `verify(task_id, code)` returns only `"PASS"` or `"FAIL"`; unknown task ids, non-string
  `code`, missing functions, syntax errors, exceptions and timeouts all return `"FAIL"`.
- Submission code is never executed in the grader process. A fresh subprocess
  (`sys.executable -I -c ...`) runs in a temporary directory with stdin from `/dev/null`,
  stdout/stderr redirected, a 4 GiB address-space limit, a 100 MB file-size limit, BLAS/OMP thread counts pinned to
  one, and its process group killed when it finishes or times out.
- Timing: 8 s for module-level execution, 4 s per individual function call, and 25 s for the
  whole submission subprocess. These are wall-clock limits; the per-call limit implements
  the `max(4 s, 4 x reference)` rule described by the task owner.
- Tests and expected values are generated deterministically in the grader process. The
  subprocess receives the inputs (including the submission source) but not the expected
  values. The payload file is unlinked before the submission runs, `sys.argv` is cleared,
  and the result file is authenticated with a random nonce.
- Submitted output is converted to a small tagged data format inside the subprocess:
  `None`, `bool`, `int`, `float`, `str`, `list`, `tuple`, and `dict` (including dict
  subclasses such as `Counter`). NumPy scalar values (`bool_`, integer, floating and
  `str_`) and standard exact numeric values (`fractions.Fraction`,
  `decimal.Decimal`) are converted to the corresponding Python scalar. Arbitrary objects, including
  objects with custom `__eq__`, are not trusted and therefore fail unless the expected
  value itself is of that kind (it never is). Stray prints do not affect the result.
- Comparison follows plain Python `==` for the accepted scalar types: `True`/`1`,
  `False`/`0`, `55`/`55.0`, and `numpy.int64` vs `int` all compare equal. Lists and tuples
  remain distinct types. For an expected `float`, an absolute difference of at most
  `1e-6` is also accepted. Dicts are compared by key/value content, ignoring order.
- No preprocessing of submitted source is done: markdown fences are a syntax error, and
  an unimported `List` annotation raises `NameError` exactly as it would when run normally.

## Per task

### P015 `string_sequence`
- Inputs: non-negative `n`, including 0, many small values, and values up to 1,000,000.
- Expected: `"0 1 ... n"` inclusive, with single spaces and no leading/trailing space.
- `string_sequence(0)` must be `"0"`. Negative `n` is not tested.

### P019 `sort_numbers`
- Inputs: strings made of the words `zero` through `nine`, separated by single spaces,
  with no leading/trailing spaces. The empty string is tested.
- Expected: the words sorted by numeric value. Repeated words are preserved.
- `sort_numbers('')` must be `''`; `split(' ')` on the empty string is not acceptable.

### P028 `concatenate`
- Inputs: lists of strings, including `[]`, lists containing `''`, and longer lists.
- Expected: the concatenation of all elements, with `[] -> ''`.

### P035 `max_element`
- Inputs: non-empty lists of ints, floats, or mixed int/float values.
- Expected: the maximum element. Empty lists and non-numeric elements are not tested.
- Float results use the global `1e-6` tolerance.

### P043 `pairs_sum_to_zero`
- Inputs: lists of ints, including empty lists, length-one lists and lists with zeros.
- Expected: `True` iff two elements at distinct positions sum to zero.
- `[0, 0] -> True`, `[0] -> False`, `[1, 3, 5, 0] -> False`. An empty list returns `False`.

### P047 `median`
- Inputs: non-empty lists of ints and floats (about 150 float lists).
- Expected: the middle element after sorting for odd lengths; the true mean of the two
  middle elements for even lengths.
- Return type does not matter if `==` holds (`3.0` for an odd int list is fine, `8` for an
  expected `8.0` is fine). Floored means are wrong. Float results use the `1e-6` tolerance.

### P053 `add`
- Inputs: Python ints and bools only (no floats). Integers range up to roughly `10^29` and
  may be negative.
- Expected: the exact sum. `add(True, True) == 2`, and 64-bit overflow is not acceptable.

### P055 `fib`
- Inputs: `n = 0..86`, plus `False` and `True`.
- Expected: the exact integer Fibonacci number, with `fib(0) == 0`, `fib(False) == 0`,
  `fib(True) == 1`, and `fib(86) == 420196140727489673`.
- A float Binet formula is wrong at this range, and naive exponential recursion exceeds
  the 4 s per-call limit.

### P064 `vowels_count`
- Inputs: plain ASCII letters (any case), including the empty string; many strings end in
  `y` or `Y`. Non-letters, spaces and accented letters are not tested.
- Expected: count of `a e i o u` (case-insensitive) plus one if the final character is
  `y` or `Y`. `vowels_count('') == 0`. A `y` that is not final is not a vowel.

### P075 `is_multiply_prime`
- Inputs: every integer from `-102` through `99`.
- Expected: `True` iff the integer is a product of exactly three primes counted with
  multiplicity. Thus `8 = 2*2*2`, `12 = 2*2*3`, `18`, `20`, `45`, `98` and `99` are true.
- All values `<= 1` (zero and negatives) are `False`.

### P077 `iscube`
- Inputs: integers with `|a| <= 10^26`, including about 70 negative values, zero, unit
  values, exact positive/negative cubes, near-cubes and general non-cubes.
- Expected: `True` iff `a` is exactly the cube of an integer (`-1 -> True`, `0 -> True`).
- Nothing above about `10^26` is tested. A linear scan is too slow; float cube-root
  rounding with an exact verification is fast enough at this size.

### P095 `check_dict_case`
- Inputs: dictionaries whose keys are all strings. Empty dicts are tested.
- Expected: `False` for an empty dict; otherwise `True` iff every key satisfies
  `str.islower()` or every key satisfies `str.isupper()`.
- A key with no cased letters (`'1'`, `'2019'`, `'8'`, `'_'`, `''`, ...) is neither lower
  nor upper. Mixed letters/digits/underscores/symbols are judged by their letters:
  `'first_name'` and `'or$50,00ange'` are lower case. The integer-key example from the
  statement is not exercised because the task owner specified that all tested keys are
  strings.

### P107 `even_odd_palindrome`
- Inputs: `n = 1..1000`, including many palindromic and boundary values.
- Expected: a tuple `(even_count, odd_count)` for integer palindromes in `[1, n]`.
- A list is not equal to a tuple and therefore fails. Integer zero is not in the range.

### P111 `histogram`
- Inputs: strings of lowercase letters separated by spaces, with many extra, leading and
  trailing spaces; the empty string is tested. All-space-only strings are not tested.
- Expected: a dict containing every most-frequent letter and its count. Empty tokens are
  ignored (`histogram('') == {}`); ties include all tied letters.

### P116 `sort_array`
- Inputs: lists of non-negative ints (including duplicates and the empty list), plus the
  single negative example `[-2, -3, -4, -5, -6]`.
- Expected: sorted by the number of `1` bits in `abs(x)` ascending, then by signed value
  ascending. `[1, 5, 2, 3, 4] -> [1, 2, 4, 3, 5]`, `[1, 0, 2, 3, 4] -> [0, 1, 2, 4, 3]`,
  and the negative example gives `[-4, -2, -6, -5, -3]`.
- Plain ascending order is wrong. The negative bit count uses the absolute value.

### P121 `solution`
- Inputs: non-empty lists of ints, including negatives and zeros.
- Expected: the sum of odd-valued elements at zero-based even indices (1st, 3rd, ...).
- For `[5, 8, 7, 1]` the result is `12`; for `[3, 3, 3, 3, 3]` it is `9`.

### P125 `split_words`
- Inputs: strings containing spaces and/or newlines (runs and leading/trailing whitespace
  included), strings containing commas with no empty comma-pieces, and lowercase-letter
  strings with no whitespace or comma. Tabs and carriage returns are not tested; empty
  and all-whitespace-only strings are not tested.
- Expected:
  1. If any whitespace is present, split exactly like Python `str.split()` with no
     arguments (collapse runs, discard leading/trailing empty pieces).
  2. Otherwise, if a comma is present, split on commas.
  3. Otherwise, return the number of lowercase letters whose alphabet index
     `ord(ch) - ord('a')` is odd.
- Whitespace takes precedence over commas: `"Hello, world!"` becomes
  `["Hello,", "world!"]`.

### P131 `digits`
- Inputs: positive integers, including numbers with zeros, all-even digits, all-odd digits
  and large values.
- Expected: the product of the odd digits, or `0` if there are no odd digits.
  `digits(4) == 0`, `digits(235) == 15`.

### P132 `is_nested`
- Inputs: strings made only of `[` and `]`, up to 469 characters, with many longer than
  300. Specific cases include `'[][]]' -> False`, `'[][][]' -> False`,
  `'[[][][' -> False`, `'[[]][[' -> True`, `'[[][]]' -> True` and
  `'[]]]]]]][[[[[]' -> False`.
- Expected: `True` iff some contiguous substring is a balanced bracket sequence with
  nesting depth at least 2. This is the contiguous reading, not the subsequence reading.
- Long flat strings such as `'[]' * 200` are false, and long fully nested strings are
  true. Enumerating subsequences is too slow.

### P160 `do_algebra`
- Inputs: `operator` lists of length at least 1 from `+ - * // **`, and `operand` lists of
  non-negative ints with length `len(operator) + 1`. Division by zero is not tested.
- Expected: the value of the flat infix expression evaluated with normal Python operator
  precedence and associativity (`**` is right-associative; `*` and `//` share precedence
  and are left-associative; `+` and `-` share precedence and are left-associative).
- Example: `['+', '*', '-'], [2, 3, 4, 5] -> 9`. Left-to-right reduction is wrong.
