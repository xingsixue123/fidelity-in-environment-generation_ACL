# Grading decisions

`verifier.py` loads each submission in a fresh `sys.executable` subprocess. The submission is never executed in the parent grader. Module-load errors, missing functions, exceptions, incorrect results, and timeouts all produce `FAIL`; output printing is discarded. Each task's cases run in one process with a 7-second wall-clock timeout, a 4-second CPU limit, a 1-GiB address-space limit, and a 1-MiB file-size limit. A timed-out process group is killed. Results use Python equality against independently computed expected values.

The tests cover the statements and supplied graded examples, including edge and performance cases. Inputs outside the domains below are not required to succeed. No source formatting, annotations, helper-function, or implementation-style requirements are imposed.

## P015 — `string_sequence`

- Domain: nonnegative integers.
- Expected: decimal integers from 0 through `n`, joined by one space.
- Tests include zero, singleton ranges, examples, and ranges through 50.

## P019 — `sort_numbers`

- Domain: strings containing space-delimited English numerals `zero` through `nine`; the empty string is included.
- Expected: stable numeric ascending order, preserving duplicates, with single-space output; empty input maps to empty output.
- Tests include reverse order, duplicates, singletons, and mixed values.

## P028 — `concatenate`

- Domain: lists of strings, including empty lists and empty/Unicode strings.
- Expected: direct concatenation with no separator.
- Required annotations or imports are not supplied by the grader; a submission that refers to `List` without importing it fails to load.

## P035 — `max_element`

- Domain: nonempty lists of mutually comparable numeric values, principally integers.
- Expected: the maximum value, including for all-negative inputs.
- The 34-element case from the graded examples is included to reject exponentially slow repeated recursion.

## P043 — `pairs_sum_to_zero`

- Domain: lists of integers; empty strings and tuples are also treated as empty collections, matching the graded empty-string case.
- Expected: `True` when two positions contain opposite values. Two zeroes qualify; one zero does not.
- Input mutation is not graded because the statement does not prohibit it.

## P047 — `median`

- Domain: nonempty numeric lists.
- Expected: the middle sorted value for odd length and the arithmetic mean of the two middle values for even length.
- The docstring's `15.0` example is arithmetically inconsistent. Following the explicit graded result, the expected value for `[-10, 4, 6, 1000, 10, 20]` is `8.0`.

## P053 — `add`

- Domain: integers, including negative values, zero, and large values.
- Expected: ordinary integer addition.

## P055 — `fib`

- Domain: nonnegative integers, since the graded examples explicitly require `fib(0) == 0`.
- Expected: `F(0)=0`, `F(1)=1`, then standard recurrence.
- Tests through `n=200`, including `n=63`, reject naive exponential recursion while allowing iterative or other efficient exact algorithms.

## P064 — `vowels_count`

- Domain: arbitrary strings, including empty strings.
- Expected: case-insensitive count of `a`, `e`, `i`, `o`, and `u`, plus one if the final character is `y` or `Y`.
- A nonfinal `y` does not count; a final `y` counts even when no other vowel occurs.

## P075 — `is_multiply_prime`

- Domain: integers below 100, including zero and negative integers.
- Expected: `True` exactly for positive integers with exactly three prime factors counted with multiplicity; nonpositive inputs are false.
- Every integer from -120 through 99 is checked. This includes repeated-factor products such as 8 and products such as 98.

## P077 — `iscube`

- Domain: arbitrary integers, including negative and very large integers.
- Expected: exact integer-cube detection, with negative cubes accepted.
- Tests include zero, signed cubes, adjacent noncubes, the large graded cases, and values around `10**60`; linear scans and floating-point approximations are not sufficient.

## P095 — `check_dict_case`

- Domain: dictionaries with arbitrary values and keys tested for the stated string-key condition.
- Expected: nonempty dictionaries for which every key is a string and either every key satisfies `str.islower()` or every key satisfies `str.isupper()`.
- Thus uncased-only keys such as `'5'` and `''` fail, mixed cases fail, and non-string keys fail. Lowercase/uppercase strings containing digits or underscores can pass.

## P107 — `even_odd_palindrome`

- Domain: the complete stated range `1 <= n <= 1000`.
- Expected: `(even_count, odd_count)` of base-ten palindromes from 1 through `n`, inclusive; parity refers to the integer, not its digit count.
- All 1000 allowed inputs are tested.

## P111 — `histogram`

- Domain: empty strings and whitespace-separated lowercase-letter tokens in the forms illustrated by the statement.
- Expected: only tokens attaining the maximum frequency, with their counts; all tied winners are returned and empty input gives `{}`.

## P116 — `sort_array`

- Domain: integer lists, including negative values because the statement and graded tests include them.
- Expected: ascending sort by `(bin(x).count('1'), x)`, matching the accepted graded implementation. This resolves the malformed positive example in favor of `[1, 2, 4, 3, 5]` and gives `[-4, -2, -6, -5, -3]` for the negative example.
- Tests include zero, mixed signs, duplicates, empty input, and large integers.

## P121 — `solution`

- Domain: nonempty integer lists.
- Expected: sum of odd values at zero-based even indices (positions 1, 3, 5, ... in one-based terminology).
- Negative odd values are included.

## P125 — `split_words`

- Domain: strings using the space/comma forms in the statement and graded tests.
- Expected: if a literal space occurs, use whitespace `split()` so repeated/leading/trailing spaces do not create empty fields. Otherwise, if a comma occurs, use `split(',')`. Otherwise count lowercase characters whose zero-based alphabet offset is odd.
- Space splitting takes precedence over commas. Odd-letter counting ignores uppercase and nonletters.

## P131 — `digits`

- Domain: positive integers.
- Expected: product of all odd decimal digits, or zero if there are none. Zero digits do not reset an existing product.
- Tests include all-even inputs, repeated odd digits, embedded zeroes, and large integers.

## P132 — `is_nested`

- Domain: strings containing only square brackets, including empty and unbalanced strings.
- Expected: following the graded oracle's balance/depth interpretation, scan from left to right, reject a closing bracket when no opening bracket is active, and return true as soon as two opening brackets are simultaneously active. The remainder is then irrelevant, and trailing unmatched opening brackets are permitted, as required by `[[]][[` being true; this deliberately rejects `[][][]` despite the broader formal interpretation of arbitrary subsequences.
- Given examples, tricky cases such as `[][][]` and `[]][[]]`, and every bracket string of lengths 1 through 9 are tested.

## P160 — `do_algebra`

- Domain: valid operator/operand lists under the stated length rules, nonnegative operands, and the five listed operators. Test expressions avoid division by zero and impractically large exponentiation.
- Expected: Python binary-operator precedence and associativity: exponentiation first and right-associative, then multiplication/floor division left-associatively, then addition/subtraction left-associatively.
- Tests cover each operator, mixed precedence, repeated operators, exponent chains, zero, and longer expressions. Evaluation is of the whole expression, not sequential accumulation.
