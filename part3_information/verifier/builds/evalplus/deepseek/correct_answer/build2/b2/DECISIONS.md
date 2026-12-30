# Grader decisions

## Execution model

- `verify(task_id, code)` accepts only the listed task ids and a `str` program.
  Unknown ids, non-strings, malformed programs, missing functions, exceptions,
  missing results, extra results, timeouts, and oversized results all produce
  `FAIL`.  The public function catches every exception and never raises.
- Submitted source is never executed in the grader process.  It is written to
  a temporary directory and run with a fresh `sys.executable -I` subprocess.
  The runner executes the source with `__name__ == "__submission__"`, looks up
  the required function by name, and calls it with positional arguments.
- Standard output and standard error are sent to `DEVNULL`, so submissions may
  print freely.  The subprocess has an 8 second wall-clock limit.  A separate
  session is used, and the entire process group is killed on timeout.
- Tests are fixed, deterministic, and generated in `verifier.py`; there are no
  external data files.  A small deterministic RNG seed supplies extra random
  coverage.  Expected values are computed only in the grader process.
- Results are transferred through a JSON file using explicit type tags, so
  tuples, lists, dicts, strings, booleans, ints, and floats are distinguished.
  Encoding is depth/node/size limited; oversized results fail.

## Comparison rules

- Booleans require an actual `bool`.
- Integers require an integer numerically equal to the expected value; an
  integral float is also accepted when numerically equal.  Floats use
  `math.isclose(rel_tol=1e-9, abs_tol=1e-9)`.  `bool` is never accepted where
  a number is expected.
- Strings must match exactly.
- Lists and tuples must have the exact container type and length, with
  recursively matching elements.
- Dicts must have exactly the expected entries; keys and values are compared
  recursively.
- Any call that raises, returns an unsupported type, or fails a case fails the
  whole submission.

## Per-task inputs and oracles

- `P015`: `n` is an integer `>= 0`; output is exactly the space-separated
  sequence `0..n`.  Tested including `n = 0` and values through 200.
- `P019`: input is space-separated words among `zero` through `nine`; empty
  input is accepted as the empty sequence.  Words are ranked numerically and
  rejoined by single spaces.
- `P028`: input is a list of strings, including empty lists, empty strings,
  unicode strings, and moderately long lists.  Output is their concatenation.
- `P035`: input is a non-empty list of numbers.  Empty lists are outside the
  stated domain and are not tested.  Output is the maximum element.
- `P043`: input is a list of integers (empty allowed).  The two elements must
  be at distinct indices; `[0, 0]` is therefore `True` while `[0]` is `False`.
- `P047`: input is a non-empty list of numbers.  The standard median is used:
  middle element for odd length, arithmetic mean of the two middle elements
  for even length.  The docstring's `15.0` for
  `[-10, 4, 6, 1000, 10, 20]` is inconsistent with the usual definition; that
  list's median is `8.0`, which is also what the supplied reference returns.
- `P053`: `x` and `y` are integers (negative and large values included).
  Output is their sum.
- `P055`: `n` is an integer `>= 0`, with `F(0) = 0`, `F(1) = 1`.  All values
  `0..30` are covered, including the docstring examples.
- `P064`: input is a word (possibly empty).  Vowels are `a,e,i,o,u`; `y` counts
  only when it is the final character.  Matching is case-insensitive.  Output
  is an integer count.
- `P075`: valid inputs are integers `0 <= a < 100`; all 100 values are tested.
  A number qualifies exactly when its prime factorization (with multiplicity)
  has three factors, so `8 = 2*2*2` qualifies and `30 = 2*3*5` qualifies.
- `P077`: input is any integer.  A value qualifies iff it is the exact cube of
  an integer, including negative cubes and zero.  Tested over `-100..100` and
  additional positive/negative cubes and non-cubes.
- `P095`: input is any dictionary.  Empty dictionaries return `False`.
  Otherwise the result is `True` iff every key is a string and all keys satisfy
  Python's `str.islower()`, or every key is a string and all satisfy
  `str.isupper()`.  Non-string keys make the result `False`.
- `P107`: `n` is an integer in `1..1000`.  Palindromes are counted for every
  integer in the inclusive range `1..n`; the result is the tuple
  `(even_count, odd_count)`.  Every `n` in `1..1000` is tested.
- `P111`: input is a whitespace-separated string of lowercase tokens; empty
  input is allowed.  Output is a dict containing every token whose count equals
  the maximum count (all tied tokens are included).
- `P116`: inputs are lists of non-negative integers.  The sort key is
  `(number_of_1_bits_in_binary_representation, decimal_value)`, ascending; this
  is the algorithm stated in the task and implemented by the supplied
  reference.  The docstring examples are internally inconsistent with that
  algorithm (for example `[1, 5, 2, 3, 4]` becomes `[1, 2, 4, 3, 5]`), so the
  stated algorithm/reference is authoritative.  The prompt's negative example
  is not graded because the stated domain is non-negative integers.
- `P121`: input is a non-empty list of integers.  Positions are zero-based;
  sum the odd values at positions `0, 2, 4, ...`.
- `P125`: input is a string.  If it contains any whitespace, split on
  whitespace (this takes precedence over commas).  Otherwise, if it contains a
  comma, split on commas.  Otherwise return the number of lowercase ASCII
  letters whose zero-based alphabet position is odd (`b, d, f, ...`).
- `P131`: `n` is a positive integer.  Multiply its odd decimal digits; return
  `0` if there are no odd digits.  Even digits, including zero, are ignored.
- `P132`: input contains only square brackets.  The tested semantics are:
  return `True` iff some contiguous balanced bracket substring reaches nesting
  depth at least 2 and returns to balance zero.  The wording says
  "subsequence", and a literal subsequence reading differs on strings such as
  `[][][]`; tests are deliberately restricted to strings where the
  contiguous-substring and literal-subsequence readings agree, plus all
  supplied examples.  This accepts either reasonable interpretation.
- `P160`: operator lists contain `+`, `-`, `*`, `//`, `**`; operands are
  non-negative integers; there are at least two operands and exactly one fewer
  operator.  The expression uses Python precedence/associativity, including
  right-associative `**` and floor division.  Expected values are evaluated
  from grader-built expressions using only the fixed test literals.
