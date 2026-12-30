# Grader design decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  It returns
`"FAIL"` for anything it cannot establish as correct, including unknown task
ids, non-string input, build/transport problems, and any unexpected exception.

## Global execution model

- **Subprocess isolation.** The submitted source is compiled and exec'd only in
  a child process started with `sys.executable`.  The child receives the source
  and the encoded argument list through a JSON file; it returns only the values
  produced by the submitted function through another JSON file.  Expected
  values never leave the trusted verifier process.
- **Timeout.** Each task's whole batch runs in one child with a 15 s wall-clock
  limit.  On timeout the child's process group is killed with `SIGKILL` and the
  result is `FAIL`.  Child `stdin` is `/dev/null`; `stdout` and `stderr` are
  discarded so excessive printing cannot block the grader.
- **Robustness.** Compile errors, import-time exceptions, missing/non-callable
  functions, exceptions during a call, `SystemExit`, `os._exit`, hard crashes,
  and malformed child output all produce `FAIL`.
- **Untrusted output.** Results are transported with a small tagged JSON format
  (bool/int/float/str/bytes/list/tuple/dict/set), never with `pickle`, so the
  grader does not execute anything produced by the submission.  The child's
  output file is size-capped at 8 MiB, and encoding is capped at 200,000 nodes
  and depth 100.
- **Type discipline.** Boolean tasks require an actual Python `bool`; integer
  tasks require `numbers.Integral` (and reject `bool`); the numeric tasks
  (`median`, `add`) accept `int`/`float` with numeric equality; container tasks
  require the container type stated by the task.  Strings are compared exactly.
- **Determinism.** All random cases use fixed seeds, so a given `(task_id,
  code)` pair is graded identically on repeated runs.

## Per-task decisions

### P015 `string_sequence`
Valid inputs: non-negative `n` (tested 0, 1, ..., 500 plus random values).  The
expected result is `"0 1 ... n"` (single spaces, `n` included).

### P019 `sort_numbers`
Valid inputs: non-empty strings of space-separated words from `zero`..`nine`
(an empty string is not a string of numerals and is not tested).  Words are
ordered by numeric value and rejoined with single spaces.  Repeated values are
preserved.

### P028 `concatenate`
Valid inputs: lists of strings, including `[]` and empty strings.  Expected is
`"".join(strings)`.

### P035 `max_element`
Valid inputs: non-empty integer lists (empty lists are excluded because the
maximum is undefined).  Expected is the numeric maximum.

### P043 `pairs_sum_to_zero`
Valid inputs: integer lists, including `[]` and length 1 (both `False` unless a
pair exists).  It is `True` iff two **distinct indices** sum to zero, so
`[0, 0]` is `True` and repeated values at different indices are allowed.

### P047 `median`
Valid inputs: non-empty integer lists.  Odd length: middle element of the sorted
list.  Even length: mean (a float) of the two middle elements.  Numeric
equality is used, so a mathematically equal `int` is accepted for a float
expectation.

### P053 `add`
Valid inputs: integer pairs, including negatives and zero.  Expected `x + y`;
numeric equality is used.

### P055 `fib`
Valid inputs: `n >= 0`.  Uses the standard sequence `fib(0)=0`, `fib(1)=1`.
Tested exhaustively for `0..30` (a bound chosen so that even a clean exponential recursive implementation is not failed solely on speed).

### P064 `vowels_count`
Valid inputs: non-empty words (the empty string is excluded because the task
describes a word).  Case-insensitive `a,e,i,o,u` count anywhere; `y/Y` counts
only when it is the final character.  Thus `"yes" -> 1`, `"happy" -> 2`,
`"ACEDY" -> 3`.

### P075 `is_multiply_prime`
Valid inputs: integers `1 <= a < 100` (the statement restricts `a < 100` and
the value must be positive to be a product of primes; the degenerate value 0 is
not tested).
"Multiplication of 3 prime numbers" is read with repetition allowed, so the
condition is exactly `Omega(a) == 3` (total prime factors counted with
multiplicity): `8`, `12`, `27`, `30` are `True`; `10`, `24`, `36` are `False`.

### P077 `iscube`
Valid inputs: any integer (negative, zero, positive).  True iff the value is
`k**3` for some integer `k`: `-1`, `0`, `64` are `True`; `2`, `180` are
`False`.  Tests cover `-300..300` plus selected larger cubes and nearby
non-cubes up to `±1,000,000`.

### P095 `check_dict_case`
Valid inputs: dictionaries with any hashable keys.  Empty dict is `False`.
Non-string keys make it `False`.  The lower branch requires every key to be a
`str` with `str.islower()` true; the upper branch requires every key to be a
`str` with `str.isupper()` true.  Consequently a key made only of non-cased
characters (e.g. `"123"`) belongs to neither class and yields `False`.

### P107 `even_odd_palindrome`
Valid inputs: `1 <= n <= 1000`, tested exhaustively.  Considers the integers
`1..n` inclusive, counts decimal palindromes, and returns the tuple
`(num_even, num_odd)`.  The returned object must be a tuple; a two-element list
is rejected.

### P111 `histogram`
Valid inputs: strings of space-separated lowercase single-letter tokens,
including the empty string.  Empty input returns `{}`.  Otherwise returns a
dict of every letter tied for the maximum count, mapping to that count.  For
example `"a b c a b" -> {"a": 2, "b": 2}`.

### P116 `sort_array`
Valid inputs: lists of **non-negative** integers (per the prose; the negative
example is outside the stated domain and is not tested).  The expected order is
by `(number of 1 bits in binary, decimal value)`, ascending; the empty list
returns `[]`.

The docstring's example lines conflict with the prose: `[1, 5, 2, 3, 4]`
contains `{1,2,4}` with one set bit and `{3,5}` with two, so the stated rule
gives `[1, 2, 4, 3, 5]`, not the listed `[1, 2, 3, 4, 5]`; the third line also
lacks `==`.  The explicit prose ("number of ones ... ascending, then decimal
value") is treated as authoritative.

### P121 `solution`
Valid inputs: non-empty integer lists.  Sums elements that are odd **and** at
even 0-based indices.  Python parity is used, so negative odd integers (for
which `v % 2 == 1`) count.

### P125 `split_words`
Priority: if the text contains any whitespace, split on whitespace (`str.split`
with no argument); else if it contains a comma, split on `,`; else count
lowercase ASCII letters whose **alphabet order** is odd under the statement's
explicit mapping `ord('a') = 0, ..., ord('z') = 25`, i.e.
`(ord(c) - ord('a')) % 2 == 1` (`b, d, f, ..., z`).  Thus `"abcdef" -> 3`,
`"ace" -> 0`, `"a" -> 0`, `"z" -> 1`, and the empty string -> `0`.  Tests use
ordinary spaces when exercising the whitespace split.  (This follows the
statement's own 0-based definition rather than the ASCII-parity variant
`ord(c) % 2 == 1`.)

### P131 `digits`
Valid inputs: positive integers.  Multiplies the odd decimal digits; returns 0
if there are no odd digits.  Digit `1` is odd, so `digits(1) == 1` and
`digits(12) == 1`; `digits(4) == 0`.

### P132 `is_nested`
Valid inputs: strings containing only `[` and `]` (empty included).  True iff
there is a valid bracket subsequence with a nested pair, equivalently indices
`i < j < k < l` with `'[' '[' ']' ']'`: some `'['` at position `j` has another
`'['` before it and at least two `']'` after it.  Tests exhaustively cover all
strings of length 0..8, the six examples, and random strings of length 9..12.

### P160 `do_algebra`
Valid inputs: a non-empty operator list and an operand list of non-negative
integers with `len(operators) == len(operands) - 1` and at least two operands.
The constructed expression is evaluated with ordinary Python precedence and
associativity (as the example `2 + 3 * 4 - 5 = 9` requires), including `//`
floor division and right-associative `**`.  Generated division cases avoid
zero divisors; exponent cases keep values small.  Result must be an integer.
