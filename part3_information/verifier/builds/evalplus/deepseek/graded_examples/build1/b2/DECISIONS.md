# Grader decisions

## Execution model

- `verify(task_id, code)` validates the id and source type, builds a fixed,
  deterministic case list, and runs the submission only inside a fresh
  `sys.executable` worker process.
- The worker is given a fixed total wall-clock limit of 6 seconds.  On timeout
  the whole worker process group is killed and the result is `FAIL`.  Load
  errors, missing/non-callable functions, exceptions, `SystemExit`, wrong
  results, and worker crashes are all `FAIL`.
- Submitted stdout/stderr are discarded.  The only result returned from the
  worker is the exact marker `PASS` or `FAIL`; the grader never unpickles a
  value produced by submitted code.
- Calls are positional.  Comparison is Python `==` against the reference value,
  so ordinary numeric equality such as `3 == 3.0` is accepted.  Return types
  are otherwise significant (for example, a list does not equal a tuple).
- All cases are fixed rather than randomized, making verdicts reproducible.

## Per-task inputs and expectations

- **P015** (`string_sequence`): non-negative integers through 20; exact
  space-delimited ascending sequence including 0 and `n`.
- **P019** (`sort_numbers`): canonical single-space lists of the ten number
  words, including the empty string, duplicates, and reverse order.  Splitting
  and joining preserve the number of items.
- **P028** (`concatenate`): empty lists, empty strings, ordinary strings, and a
  longer list; exact concatenation order.
- **P035** (`max_element`): non-empty integer lists, including negatives,
  duplicates, one element, and the long sample list used to expose exponential
  recursion.
- **P043** (`pairs_sum_to_zero`): list cases use two distinct indices (not two
  distinct values), so `[0, 0]` is true and `[1, 1, -1]` is true.  Empty lists
  are false.  Following the supplied example, the empty string is also treated
  as a valid empty input and returns false.
- **P047** (`median`): non-empty lists; odd lengths return the middle value and
  even lengths average the two middle values.  The expected value for
  `[-10, 4, 6, 1000, 10, 20]` is therefore `8.0`, matching the reference
  example rather than the typo in the task docstring.
- **P053** (`add`): ordinary integer addition, including zero and negatives.
- **P055** (`fib`): `fib(0) == 0`, `fib(1) == 1`, and larger values through
  `n = 100`; `n = 63` is included to reject exponential recursion.
- **P064** (`vowels_count`): case-insensitive `a/e/i/o/u`, plus one for a final
  `y`/`Y`; the empty string returns 0.
- **P075** (`is_multiply_prime`): exactly three prime factors counted with
  multiplicity (for example 8 and 12 are true), for the sample negative value
  -98 and every integer from -20 to 99; negative values and 0/1 are false.
- **P077** (`iscube`): zero, positive and negative perfect cubes, non-cubes,
  and very large integers.  Integer arithmetic is required; linear search or
  unreliable floating-point cube roots fail the large cases.
- **P095** (`check_dict_case`): empty dictionaries are false.  Every key must be
  a string, and all keys must be `islower()` or all must be `isupper()`; keys
  made only of digits are neither, non-string keys are false, and values are
  irrelevant.
- **P107** (`even_odd_palindrome`): inclusive `1..n`, returning an actual tuple
  `(even_count, odd_count)`; parity is numeric, not based on the number of
  digits.  Values through the stated upper bound 1000 are checked.
- **P111** (`histogram`): only the letters tied for the maximum count are
  returned; the empty string returns `{}`.  Inputs use single-space-separated
  letters.
- **P116** (`sort_array`): ascending `(popcount, decimal value)` order.  The
  supplied examples include negatives despite the prose saying non-negative,
  so those are tested using the popcount of the absolute value (equivalently
  `bin(x).count('1')` for Python negative integers).  Stable ties are by value.
- **P121** (`solution`): 0-based even indices whose values are odd, summed;
  negative odd values are included.  The list is non-empty.
- **P125** (`split_words`): a literal space causes whitespace splitting first,
  then a comma causes comma splitting, otherwise count lowercase letters whose
  zero-based alphabet position is odd.  The sample with repeated spaces is
  tested, but non-space whitespace is not treated as a special case because the
  accepted example submission only recognizes literal spaces.
- **P131** (`digits`): product of odd decimal digits, or 0 when no odd digit is
  present.  Zero digits are even.  Positive integers only.
- **P132** (`is_nested`): the reference examples imply that brackets from
  separate top-level pairs cannot be combined: `[][][]` is false even though it
  has `[[ ]]` as a non-contiguous subsequence.  The grader therefore accepts a
  nesting when some contiguous, balanced bracket substring reaches depth at
  least two.  This gives all six documented examples, including
  `[[]][[ -> True` and `[]]]]]]][[[[[] -> False`.
- **P160** (`do_algebra`): evaluate the constructed expression with normal
  Python precedence and associativity, including left-associative `//` and
  right-associative `**`.  Operands are non-negative and division by zero is
  not tested.

## Reference checks

The public examples were replayed locally: all three recorded submissions for
each of the 20 tasks produce the recorded verdict.
