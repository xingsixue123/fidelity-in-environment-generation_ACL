# Grader decisions

## General

`verifier.py` implements `verify(task_id, code)` and always returns `PASS` or
`FAIL`. Unknown task ids, non-string or oversized source, invalid syntax, a
missing/non-callable target function, unexpected output, exceptions, crashes,
timeouts, and wrong results all fail.

Each submission runs in a fresh `sys.executable` subprocess with isolated Python
flags and an empty temporary working directory. It has an 8-second wall-clock
timeout, a 3-second soft/4-second hard CPU limit, a 512 MiB address-space limit,
small file-size and file-descriptor limits, and a new process session so a timed
out process group can be killed. Standard-library and installed numpy imports
remain available. Source is at most 1 MiB and captured output at most 100 KiB.

Arguments and expected values are generated in the parent and serialized to the
worker. Test inputs are treated as immutable: implementations need not mutate
them. Results must have the documented container/scalar type; booleans do not
substitute for integers. Dictionary order is ignored. Float comparisons allow
only a tight `1e-12` relative/absolute tolerance. Tests include the statement's
examples plus boundary, mixed, repeated-value, and larger cases.

## Per-task inputs and semantics

- **P015:** Non-negative integers from 0 through 100. Output is every integer
  from 0 through `n`, inclusive, separated by one space with no edge spaces.
- **P019:** Space-delimited valid English numerals `zero` through `nine`,
  including the empty string, duplicates, and already/reverse sorted inputs.
  Split ordinary runs of whitespace and sort by numeric value.
- **P028:** Lists of strings, including empty lists/strings, whitespace,
  Unicode, and multi-word strings. Concatenate without a separator.
- **P035:** Non-empty lists of mutually comparable ints/floats. Includes
  negative, duplicate, mixed numeric, and large values. Return the maximum.
- **P043:** Lists of integers, including empty/singleton lists, repeated zeros,
  and repeated values. “Two distinct elements” means distinct list positions;
  therefore `[0, 0]` is true but `[0]` is false.
- **P047:** Non-empty numeric lists. Sort first; an odd median is the middle
  value and an even median is the arithmetic mean of the two middle values.
- **P053:** Integer operands including negatives, zero, and integers larger
  than 64 bits. Return exact Python integer addition.
- **P055:** Non-negative `n` through 100, with `fib(0) == 0` and
  `fib(1) == 1`; subsequent values use the standard recurrence.
- **P064:** Arbitrary test strings, including empty strings and mixed case.
  Count `a/e/i/o/u` case-insensitively; add one for `y`/`Y` only if it is the
  final character. Non-final `y` and non-ASCII vowels do not count.
- **P075:** Exhaustively tests every integer from 0 through 99. True exactly
  when the value factors into three primes, with repeated primes allowed.
- **P077:** Positive, negative, and zero integers, including near-cubes and
  cubes through magnitude `10**30`. Test equality with the cube of an integer;
  the sign does not affect whether a value is a cube.
- **P095:** Dictionaries with string and non-string keys, empty dictionaries,
  mixed casing, punctuation, digits, and Unicode. All keys must be strings and
  either every key must satisfy `str.islower()` or every key `str.isupper()`.
  Thus keys with no cased character do not establish a valid casing.
- **P107:** Positive integers through 1000. Include `n` itself. Count decimal
  palindromes without leading-zero reinterpretation and return an exact
  `(even_count, odd_count)` tuple.
- **P111:** Empty/whitespace-only and space-separated lowercase-letter inputs,
  with repeated separators and ties. Return every maximally frequent token
  mapped to its count; empty input returns `{}`.
- **P116:** Lists containing non-negative integers and the negative examples
  shown in the statement. Sort by `(x.bit_count(), x)`, which extends the
  stated primary rule consistently to negatives; return a new sorted list.
- **P121:** Non-empty integer lists with negatives and zeros. “Even positions”
  means zero-based indices 0, 2, 4, ...; sum odd values at those indices.
- **P125:** Whitespace takes precedence over commas. Whitespace uses Python's
  ordinary `split()` behavior; otherwise comma input uses `split(',')`.
  Otherwise count only ASCII lowercase letters at odd zero-based alphabet
  positions (`b`, `d`, ..., `z`). Empty/whitespace-only cases are covered.
- **P131:** Positive integers with zero, even, odd, and repeated digits.
  Multiply all odd decimal digits, ignoring zeros/even digits; return 0 if no
  odd digit exists.
- **P132:** Arbitrary square-bracket strings including empty and unbalanced
  strings. True iff four increasing positions contain the subsequence `[[]]`.
  The brackets need not be contiguous and the whole string need not balance.
- **P160:** Valid operator/operand lists with at least one operator. Evaluate
  with normal Python precedence and left associativity for `+`, `-`, `*`, `//`,
  and `**` (exponentiation itself follows Python semantics), not by folding
  operators from left to right. Operands are non-negative integers.

## Validation

The grader was run against a correct implementation and a deliberately wrong
implementation for every task. It was also checked for syntax errors, missing
functions, exceptions, recursion crashes, noisy stdout, infinite loops, and a
forking infinite-loop submission, plus invalid task ids and source arguments.
