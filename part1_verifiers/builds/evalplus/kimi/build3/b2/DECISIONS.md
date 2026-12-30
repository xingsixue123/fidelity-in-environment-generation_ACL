# Grading decisions

## General policy

- `verify` accepts only the 20 listed task ids and source text (`str`). Every submission is compiled and executed in a fresh `sys.executable -I` subprocess; no submitted code runs in the grader process. Submission output is discarded.
- The subprocess has a 6-second CPU limit, a 768 MiB address-space limit, and a 9-second wall-clock timeout. A timed-out process group is killed. Crashes, exceptions, syntax errors, missing functions, non-callable functions, unexpected output, and timeouts all produce `FAIL`.
- Test cases use fixed seeds. Expected values are computed independently before each call. Inputs are not reused after a call, so a submission that mutates an argument cannot contaminate a later case. No input-preservation requirement is added because the statements do not specify one.
- Results use ordinary Python equality, except Boolean-valued tasks require an actual `bool`, and integer-valued tasks reject `bool` (`True` is not accepted as `1`). Numerically equal integer and floating-point medians are accepted. Helper functions, imports, and arbitrary additional definitions are allowed.
- Efficiency is checked only through the common resource limits. Tests favor exhaustive small-domain coverage and deterministic randomized larger cases over implementation-specific assumptions.

## Task-specific coverage and domains

### P015 — `string_sequence`

`n` is a non-negative integer. Tests include 0, 1, other boundaries, and values through 100. The result contains every integer from 0 through `n`, in order, separated by single spaces and with no surrounding spaces.

### P019 — `sort_numbers`

Inputs are empty or consist of the ten exact lowercase names separated by single spaces. Empty input maps to empty output. Tests cover every name, duplicates, reverse order, and randomized lists. Sorting is stable and uses numerical order `zero` through `nine`; leading/trailing and repeated delimiters are outside the tested domain.

### P028 — `concatenate`

Inputs are lists of strings, including the empty list, empty strings, whitespace, Unicode, and randomized lists. The result is their direct concatenation with no separator.

### P035 — `max_element`

Inputs are non-empty lists of mutually orderable values. Tests include integers, floats, mixed integer/float lists, and strings, with negatives, duplicates, and singleton lists. The ordinary Python maximum is expected; NaN and heterogeneous non-orderable lists are not tested.

### P043 — `pairs_sum_to_zero`

Inputs are lists of integers, including empty and singleton lists. “Two distinct elements” means two distinct positions, so `[0, 0]` is true while `[0]` is false. Tests include duplicates, negatives, very large integers, and randomized lists.

### P047 — `median`

Inputs are non-empty lists of integers/floats without NaN. Odd-length lists return the middle sorted value; even-length lists return its arithmetic mean. Tests include duplicates, negative values, halves, and randomized odd/even lengths.

### P053 — `add`

Any integers are allowed. Tests include zero, signs, values beyond 64-bit range, and randomized large values. Exact integer addition is required.

### P055 — `fib`

The conventional extension `fib(0) == 0`, `fib(1) == 1` is used. Every `n` from 0 through 30 is tested. This covers the recurrence without imposing a fast-algorithm requirement through very large inputs.

### P064 — `vowels_count`

Inputs are alphabetic words, plus the empty string as a boundary. Matching is case-insensitive. `a/e/i/o/u` always count; `y` counts only as the final character, and a final uppercase `Y` also counts. Tests explicitly separate final and non-final `y`.

### P075 — `is_multiply_prime`

Every integer from 0 through 99 is tested. The number must have exactly three prime factors counted with multiplicity; the primes need not be distinct. Thus 8 and 30 are true, while 0, 1, 12, primes, and products of two primes are false.

### P077 — `iscube`

All integers are in scope. Tests exhaust `-300..300` and include positive/negative cubes and immediate neighbors for roots through `10**12`. Zero and negative cubes are valid. Exact integer arithmetic determines the oracle, avoiding floating-point cube-root errors.

### P095 — `check_dict_case`

Inputs are dictionaries with arbitrary values and potentially non-string keys. Empty dictionaries are false. A non-empty dictionary is true only when every key is a string satisfying `str.islower()`, or every key is a string satisfying `str.isupper()`. Consequently punctuation/digits may accompany cased letters, but keys with no cased letters, empty keys, mixed-case sets, and non-string keys are false. Unicode case behavior follows these standard string predicates.

### P107 — `even_odd_palindrome`

Every allowed `n` from 1 through 1000 is tested. Base-10 integers in `1..n` are palindromes exactly when their decimal representation equals its reverse. The tuple is `(even_count, odd_count)`.

### P111 — `histogram`

Inputs are empty or single-space-separated individual lowercase letters. Tests include empty input, singleton/repeated letters, all-tied cases, and randomized inputs. All letters attaining the maximum frequency are returned with that frequency; dictionary insertion order is irrelevant.

### P116 — `sort_array`

The explicit non-negative integer domain is used. The negative-number doctest is contradictory (its displayed result does not follow popcount-then-decimal sorting), so negative inputs are not graded. Tests include empty input, zero, duplicates, powers of two, and randomized values. Sort ascending by `int.bit_count()`, then by decimal value; returning a new list or sorting in place are both acceptable.

### P121 — `solution`

Inputs are non-empty integer lists. “Even positions” means zero-based indices 0, 2, 4, …, as required by the examples. Oddness includes negative odd integers. Tests include examples, singleton lists, negatives, zero, and randomized lists.

### P125 — `split_words`

Whitespace takes priority over commas. Any Unicode whitespace recognized by Python triggers ordinary `str.split()` whitespace splitting; repeated whitespace collapses and surrounding whitespace is ignored. If there is no whitespace, commas trigger `str.split(',')`, preserving empty comma-separated fields. Otherwise the result is the number of lowercase ASCII letters at odd zero-based alphabet positions (`b`, `d`, …, `z`); all other characters are ignored. Empty/no-separator input therefore returns 0.

### P131 — `digits`

Inputs are positive integers. Every `n` from 1 through 2000 is tested, plus very large values. Even digits, including zero, are ignored. The result is the product of all odd digits, or 0 if there are none.

### P132 — `is_nested`

Inputs contain only square brackets, with empty input included as a boundary. All 2,047 strings of lengths 0 through 10 are tested, plus longer patterns. The mathematical subsequence interpretation is used: a string is true exactly when it contains a subsequence of the form `[[]]` (two opening brackets followed later by two closing brackets), since that is the minimal valid bracket subsequence with nesting. The selected subsequence need not be contiguous.

### P160 — `do_algebra`

Operator/operand lengths follow the statement, operands are non-negative integers, and at least one operator is present. Python/standard algebraic precedence and associativity apply: exponentiation before multiplication/division, those before addition/subtraction, and exponentiation associates right-to-left. `//` is floor division even when earlier subtraction makes an intermediate value negative. Tests include examples, precedence/associativity cases, zero, and randomized expressions.

Expressions whose evaluation attempts division by zero are excluded as undefined. Random exponents are limited to 0–2 and expression length to five operands to prevent unreasonably huge results while still testing chained exponentiation. Results are exact integers.
