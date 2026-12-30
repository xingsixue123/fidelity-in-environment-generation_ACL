# Grader decisions

## Execution and comparison model

- `verify(task_id, code)` returns `"PASS"` only when every generated test for
  that task produces an acceptable result.  Unknown task ids, non-string code,
  syntax errors, missing/non-callable functions, exceptions, timeouts, and
  unsupported result objects return `"FAIL"`.
- The submitted source is written verbatim to a temporary file and executed in
  a separate `sys.executable -I` subprocess.  The grader process itself never
  executes submitted code.  No imports or other text are prepended: a missing
  `List` import or markdown fences fail as they would when run directly.
- Tests are generated deterministically in the grader process.  Only input
  arguments are sent to the child; expected values stay in the grader process.
  The child's working directory is an empty temporary directory separate from
  the files it needs, and its input file is unlinked before user code runs.
  Stdout/stderr are discarded, so stray prints do not affect grading.
- Each individual call has a `4.0 s` SIGALRM limit.  Module-level execution has
  a `4.0 s` limit.  The whole child process has a `28 s` wall-clock limit.  A
  slow, infinite, or memory/CPU-bound submission therefore fails.
- Outputs are compared with plain Python `==` semantics, implemented on a
  safe decoded form of the returned value:
  - `True`/`False` and equal integers/floats interchange (`1` passes for
    `True`, `True` passes for `1`, `55.0` passes for `55`, and vice versa).
  - `Counter(...)` compares equal to an equal `dict`.
  - A list never equals a tuple; in particular P107 requires a tuple.
  - When the expected value is a float, an absolute difference of at most
    `1e-6` is accepted.  Nested list/dict values are compared recursively.
  - numpy integer/floating/bool scalars are normalised to Python scalars.  A
    numpy array is treated as a list (so it cannot satisfy a tuple result).
  - Results whose type cannot be represented as ordinary Python data (for
    example an object with a custom `__eq__`) are rejected.  This blocks the
    accidental "always-equal object" route while retaining the accepted
    equal-value cases above.

## Per-task decisions

### P015 `string_sequence`
Inputs are `n = 0, 1, 2, 3, 5, 10, 100, 1000, 10000, 100000, 1000000`.
Expected output is `"0 1 ... n"` inclusive; in particular `0 -> "0"`.

### P019 `sort_numbers`
Words are always from `zero` .. `nine`, separated by single spaces with no
leading/trailing spaces.  `"" -> ""`, and repeated words are all kept in the
sorted result.  The 205 tests include an empty string, all ten words, and many
random repetitions.

### P028 `concatenate`
Tests include empty lists, lists containing empty strings, and random lists of
ASCII strings; the result is their exact concatenation.

### P035 `max_element`
Non-empty lists of ints, floats, and mixed int/float values, including about
230 all-float lists.  Large integers are allowed.  The result must equal the
actual maximum element; no empty list or non-numeric element is tested.

### P043 `pairs_sum_to_zero`
"Distinct" means distinct positions.  `[0, 0]` and any list with two zeros are
`True`; a single zero cannot pair with itself, so `[1, 3, 5, 0]` is `False`.
Random integer lists (including empty lists) are tested.

### P047 `median`
Lists are non-empty and contain ints, floats, or a mix.  Odd length returns the
middle element; even length returns the true arithmetic mean (never floored).
Float expectations use the `1e-6` tolerance.  The statement's second doctest
prints `15.0` for `[-10, 4, 6, 1000, 10, 20]`, but the mathematical median is
`8.0`; the grader uses the true median definition, consistent with the task
owner's clarification that an even-length list must give the true mean.

### P053 `add`
All arguments are ints, plus a few bools (`add(True, True) == 2`).  Integers up
to about `10^29` are tested and the sum must be exact.  Floats are not passed.

### P055 `fib`
`n` from `0` through `86` is tested, plus `False` and `True` (`0` and `1`).
Exact integers are required (for example `fib(86) = 420196140727489673`).
The largest case is placed first so naive exponential recursion hits the time
limit quickly.  Float Binet formulas fail the large exact cases.

### P064 `vowels_count`
The empty string is tested (`0`).  All other inputs are ASCII letters in either
case.  `a e i o u` count in either case, and a terminal `y`/`Y` adds one.
Non-letters and non-ASCII letters are not tested.

### P075 `is_multiply_prime`
Every integer from `-102` through `99` is tested.  Zero and all negative values
are `False`.  Prime factors are counted with multiplicity, so `8 = 2*2*2`,
`12 = 2*2*3`, `18`, `20`, `45`, `98`, and `99` are `True`.  Exactly three
prime factors (with multiplicity) is required.

### P077 `iscube`
`|a|` is at most about `10^26`, with many negative inputs, and the result must
be the exact answer for whether `a` is an integer cube (`-1`, `0`, and other
perfect cubes are `True`).  Large non-cubes are included so a linear scan up to
the cube root times out.  Rounding a correctly computed float cube root works
at this size.

### P095 `check_dict_case`
All tested keys are strings.  Python `str.islower()` / `str.isupper()` rules
are used: a key with no cased letter (`'1'`, `'2019'`, `'8'`, `''`, `'_'`) is
neither lower nor upper, so any dict containing one is `False`.  Keys mixing
letters with digits, underscores, or symbols are judged by their letters
(`'first_name'` and `'or$50,00ange'` are lower case).  The empty dict is
`False`.  Random keys cover lower, upper, mixed, and no-letter cases.

### P107 `even_odd_palindrome`
Tests use `1 <= n <= 1000` (boundaries and many random values).  The count is
inclusive of `n`, and the result is a two-tuple `(even_count, odd_count)`, for
example `3 -> (1, 2)` and `12 -> (4, 6)`.  Returning a list for the tuple
fails.

### P111 `histogram`
Input is lowercase-letter tokens separated by spaces.  Any number of repeated,
leading, or trailing spaces is allowed and empty tokens are ignored;
`histogram("") == {}`.  The result is a dict of all letters tied for the
maximum count with their counts.  Strings made only of spaces are not tested.

### P116 `sort_array`
The sort key is `(number of 1-bits of the absolute value, signed value)`.  Thus
`[1, 5, 2, 3, 4] -> [1, 2, 4, 3, 5]` and
`[1, 0, 2, 3, 4] -> [0, 1, 2, 4, 3]`.  The statement says non-negative inputs;
the only negative test is the statement's `[-2, -3, -4, -5, -6]`, which must
return `[-4, -2, -6, -5, -3]` (absolute-value popcount, then ascending signed
value).  All other random/list tests are non-negative.  Plain ascending order
and two's-complement popcount fail.

### P121 `solution`
Non-empty integer lists, including negative values.  Positions are zero-based:
sum every odd value at an even index.  Examples: `[5, 8, 7, 1] -> 12`,
`[3, 3, 3, 3, 3] -> 9`, `[30, 13, 24, 321] -> 0`.

### P125 `split_words`
If the text contains any whitespace (space or newline), split using Python
`str.split()` with no arguments: runs collapse and leading/trailing whitespace
produces no empty words.  If there is no whitespace but a comma, split on
commas.  If there is neither, return the number of lowercase letters whose
alphabet index is odd (`ord('a') = 0`), so `"abcdef" -> 3` and `"Hello" -> 2`.
The empty string returns `0`.  No comma input contains an empty piece.  Tabs and
carriage returns are not tested.

### P131 `digits`
Only positive integers are tested.  The result is the product of the odd
decimal digits; zero digits are ignored and contribute nothing.  If there is no
odd digit, the result is `0`.  Examples: `digits(1) == 1`, `digits(4) == 0`,
`digits(235) == 15`, `digits(101) == 1`.

### P132 `is_nested`
Contiguous reading: return `True` only if some contiguous substring is a
balanced square-bracket sequence of nesting depth at least 2.  Therefore
`[[]]` and `[[][]]` are `True`, while `[][]`, `[]`, `[][]]`, `[][][]`, and
`[[][][` are `False`.  Inputs range up to 469 characters, with many over 300;
enumerating subsequences times out.  The reference scan is quadratic.

### P160 `do_algebra`
Inputs satisfy the statement: at least one operator, operand count is one more
than the operator count, operands are non-negative integers, and operators are
from `+ - * // **`.  Expressions use normal Python precedence and
associativity (for example `2 + 3 * 4 - 5 == 9`).  Division is floor division;
zero divisors are not generated.  Expected values are computed by evaluating
the expression built from the two lists.  Left-to-right evaluation without
precedence fails.
