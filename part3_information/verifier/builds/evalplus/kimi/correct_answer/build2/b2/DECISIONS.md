# Verification decisions

## Common harness

- Each call runs the complete submission once in a fresh `sys.executable -I` subprocess. The worker executes the source, finds the required callable, and runs deterministic tests for that task.
- The wall-clock limit is 10 seconds per call. The worker also has a 7-second CPU limit, a 1 GiB address-space limit, and a 16 MiB output-file limit. On timeout, the whole subprocess group is killed. Standard output and error are discarded.
- A submission fails on invalid source, a missing/non-callable function, an exception, a crash, a timeout, or any wrong answer. Unknown task ids and non-string source also fail. `verify` catches harness errors and returns `FAIL` rather than raising.
- Results must have the same built-in type as the expected result as well as equal value. Thus a list does not substitute for a tuple, and a Boolean does not substitute for an integer. Input mutation is not separately prohibited.
- Tests use only the standard-library semantics described below. Randomized cases have a fixed seed. No submitted source is executed or deserialized in the parent process.

## Per-task contracts

### P015 — `string_sequence`
- Domain is nonnegative integers. The result is exactly `0` through `n`, inclusive, separated by single spaces with no leading/trailing space.
- Tests include zero, small values, and values through 1000. Negative `n` is not assigned a meaning.

### P019 — `sort_numbers`
- Tokens are the ten lowercase English names `zero` through `nine`; empty input is allowed. Whitespace is normalized with `split()` and output uses single spaces.
- Sorting is numeric, stable for duplicates, and not lexicographic. Tests include every token, duplicates, reversed order, irregular whitespace, empty input, and random sequences.

### P028 — `concatenate`
- Domain is a list of strings, including empty strings and Unicode. Return their concatenation in original order.
- Tests include empty/singleton lists, empty elements, Unicode, random lists, and a 500-element list. No recursion-specific implementation is required.

### P035 — `max_element`
- Domain is a nonempty list of comparable numeric values (integers and/or floats). Return the maximum using normal Python ordering.
- Tests cover negative values, duplicates, singleton lists, mixed integer/float values, sorted/reversed lists, and random lists. Empty input is excluded because no maximum is specified.

### P043 — `pairs_sum_to_zero`
- Domain is a list of integers. “Distinct elements” means distinct list positions, so `[0, 0]` is true while `[0]` is false.
- A qualifying pair may occur anywhere and in either order. Tests include empty/singleton lists, repeated zeros, repeated nonzero values, large offsets, and random lists.

### P047 — `median`
- Domain is a nonempty numeric list. Sort numerically; for odd length return the middle element, and for even length return the arithmetic mean of the two middle elements using `/ 2`.
- Tests cover odd/even lengths, duplicates, negative values, floats, unsorted input, and random lists. Empty input is excluded.

### P053 — `add`
- Domain is two integers of arbitrary size. Return their exact sum, including negative and zero values.
- Tests include the examples, signed/zero combinations, cancellation of 100-digit values, and random large integers.

### P055 — `fib`
- Domain is nonnegative integers, with `fib(0) == 0` and `fib(1) == 1`; subsequent values use the standard recurrence.
- Every value through 35 plus 50, 75, 100, and 250 is tested. These larger cases also reject exponentially slow naive recursion under the common timeout.

### P064 — `vowels_count`
- Input is a string; matching `a`, `e`, `i`, `o`, and `u` is case-insensitive. `y`/`Y` counts only when it is the final character. Other characters do not count.
- Empty input returns zero. Tests cover initial/middle/final `y`, uppercase, repeated vowels, vowel-free words, and mixed combinations.

### P075 — `is_multiply_prime`
- Domain is integers less than 100, including nonpositive values. Return whether prime factorization contains exactly three prime factors counting multiplicity; the factors need not be distinct.
- Thus 8 and 27 are true, while primes, squares of primes, and products with four factors are false. Every integer from -20 through 99 is tested.

### P077 — `iscube`
- Domain is integers, including zero and negatives. Return whether an exact integer cube root exists; floating-point approximations must not create false positives.
- Tests include every integer from -300 through 300, positive/negative cubes and their immediate neighbors at several larger magnitudes, and values through `10**30` in magnitude.

### P095 — `check_dict_case`
- Domain is a built-in dictionary. It must be nonempty and every key must be a string. All keys must satisfy `str.islower()`, or all must satisfy `str.isupper()`; values are irrelevant.
- This gives Python's usual cased-character behavior to digits, punctuation, empty strings, and Unicode. Tests cover mixed case, non-string keys, caseless keys, Unicode, empty dictionaries, and random key combinations.

### P107 — `even_odd_palindrome`
- Domain is exactly the stated `1 <= n <= 1000`. Count base-10 palindromes in the inclusive range 1 through `n`, returning `(even_count, odd_count)` as a tuple.
- Every allowed value of `n` is tested, including values immediately around multi-digit palindromes and 1000 itself.

### P111 — `histogram`
- Input contains whitespace-separated lowercase letter tokens; empty/whitespace-only input returns `{}`. Split on whitespace, find the maximum frequency, and return all letters attaining it.
- Tests include all-tie outputs, unique maxima, repeated/interleaved letters, irregular whitespace, singleton input, and random strings. Dictionary order is not significant.

### P116 — `sort_array`
- Sort by `(number_of_binary_ones, decimal_value)`, ascending, and return a new list. Zero and duplicates are included. Signed examples are treated as valid; `bin(x).count("1")` supplies the bit count for negatives (equivalently, the bit count of `abs(x)`).
- The displayed order in the negative doctest conflicts with the stated primary bit-count rule. The grader follows the stated rule and supplied reference: `[-2, -3, -4, -5, -6]` becomes `[-4, -2, -6, -5, -3]`, not the displayed `[-6, -5, -4, -3, -2]`.
- Tests cover empty input, zero, duplicates, positive/negative mixtures, tie-breaking, and random signed arrays.

### P121 — `solution`
- Domain is a nonempty list of integers. Positions are zero-based for implementation purposes: sum odd values at indices 0, 2, 4, and so on. Negative odd values count.
- Tests include the examples, singleton/even-only lists, zeros, negatives, repeated values, and random lists.

### P125 — `split_words`
- Whitespace splitting has first priority and uses `str.split()`. Only if there is no whitespace, comma splitting is used with `str.split(",")`, preserving empty comma-separated fields. If neither separator occurs, count ASCII lowercase letters at odd zero-based alphabet positions (`b`, `d`, ..., `z`).
- Uppercase letters and punctuation do not count in the fallback. Tests cover separator priority, spaces/tabs/newlines, leading/trailing commas, empty input, mixed case, punctuation, and random separator-free strings.

### P131 — `digits`
- Domain is positive integers. Multiply all odd decimal digits, ignore even digits including zero, and return zero if there are no odd digits.
- Every integer from 1 through 1000 is tested, plus zero-containing values, all-even/all-odd values, and 100-digit values.

### P132 — `is_nested`
- Input contains only square brackets. Return true if some bracket subsequence is itself balanced and reaches nesting depth at least two. Extra unmatched brackets may surround that subsequence; concatenated depth-one pairs do not qualify.
- This interpretation matches all examples, including `[[]][[` being true and `[]]]]]]][[[[[]` being false. Every bracket string of length 0 through 12 is exhaustively tested, followed by longer structured and random cases.

### P160 — `do_algebra`
- Operators and operands satisfy the stated length constraints; operands are nonnegative integers and operators are `+`, `-`, `*`, `//`, and `**`.
- Build one expression and use Python precedence and associativity: exponentiation binds tightest and is right-associative, multiplication/floor division precede addition/subtraction, and floor division follows Python's negative-result semantics.
- Tests include every operator, precedence/associativity discriminators, zero operands, longer expressions, and random valid expressions. Expressions requiring division by zero are excluded because the statement gives them no result.
