# Grading decisions

## Harness

- The submitted source is compiled exactly as supplied. No imports are injected, markdown fences are not removed, and a missing or non-callable target function fails.
- Each `verify` call starts one isolated `sys.executable -I` subprocess. Submission output goes to the null device. Compilation errors, exceptions, exits, crashes, missing results, and timeouts all return `FAIL`; `verify` itself catches all exceptions.
- Every input has a `SIGALRM` deadline of `max(4 seconds, 4 * measured reference time)`. A 28-second parent watchdog and process-group kill handle submissions that interfere with signals or leave child processes.
- Expected values are computed locally by the references in `verifier.py`. Inputs are deterministic and include statement examples, edge cases, generated valid inputs, and efficiency cases.
- Comparison uses ordinary `==` semantics. Numeric type substitutions such as `1` for `True`, `55.0` for `55`, and numpy scalars are accepted; an equal `Counter` is accepted for a dictionary. Lists and tuples remain unequal. A custom object whose `__eq__` makes it equal is treated like any other `==`-equal result.
- Where the expected result is a float, exact equality or absolute error at most `1e-6` passes. Recursion, mutation of an input, helper functions, imports, and printed output do not themselves cause failure.
- This is process isolation, not a security sandbox: submissions run with the grading account's ordinary permissions. No attempt is made to defend against native-code exploits or a submission deliberately tampering with its harness files.

## Tasks

### P015 — `string_sequence`

Tests nonnegative integers, including 0, small values, and 1,000,000. The result is exactly `' '.join(str(i) for i in range(n + 1))`; negatives are not tested. The large input also rejects implementations with impractical quadratic concatenation.

### P019 — `sort_numbers`

Tests the empty string, single words, all ten words, reversed order, and repeated words. Words are stably sorted by their numeric value and every repeated copy is retained. Valid nonempty input uses single spaces without surrounding spaces.

### P028 — `concatenate`

Tests empty and singleton lists, empty strings, ordinary ASCII, spaces, Unicode strings, and a longer list. The expected result is direct concatenation without a separator.

### P035 — `max_element`

Tests nonempty integer, float, and mixed numeric lists, including negatives, duplicates, singletons, large integers, zero with signed zero, and infinities. There are 230 generated all-float lists. Empty lists, strings, NaN, and other element types are not tested. The result must equal the largest element.

### P043 — `pairs_sum_to_zero`

Tests empty and singleton lists, examples, positive and negative pairs, duplicates, large integers, and repeated zeros. Distinct means distinct positions, so `[0, 0]` is true while a lone zero is false. Additional generated integer lists cover pairs away from the start and end.

### P047 — `median`

Tests nonempty odd- and even-length lists, duplicates, negatives, large integers, and 150 generated float lists. Even-length results are the arithmetic mean, not an integer quotient. Result numeric type is unrestricted when equality holds; float tolerance follows the harness rule.

### P053 — `add`

Tests positive, negative, zero, mixed-sign, boolean, and exact large-integer addition. Inputs include `True`/`False` and magnitudes around `10**29`. Floats are not tested.

### P055 — `fib`

Tests every integer from 0 through 86, plus `False` and `True`, with `fib(0) == 0`, `fib(1) == 1`, and `fib(86) == 420196140727489673`. Exact integers are required. The initial `n = 86` case exposes exponential recursion and floating-point Binet formulas.

### P064 — `vowels_count`

Counts `a`, `e`, `i`, `o`, and `u` case-insensitively, plus `y` or `Y` only as the final character. Tests include the empty string, examples, terminal and internal `y`, all-vowel and no-vowel words, and generated ASCII-letter strings. Non-ASCII and non-letter characters are not tested.

### P075 — `is_multiply_prime`

Tests all integers 1 through 99 and 30 nonpositive values down to -102. True exactly when prime-factor multiplicity is three, so repeated factors count: 8, 12, 18, 20, 45, 98, and 99 are true. Zero and negatives are false; values at or above 100 are not tested.

### P077 — `iscube`

Tests zero, small positive and negative values, exact cubes, values adjacent to cubes, and generated integers through roughly `1.25e26`. About 70 explicit large negative cases are included. The result reflects exact integer-cube status, including negative cubes. Large cases appear first to reject linear cube-root searches.

### P095 — `check_dict_case`

Uses `str.islower()` and `str.isupper()` on each key. A nonempty dictionary passes if every key is lower-case or every key is upper-case. Empty dictionaries and keys with no cased character, including `''`, digits, and punctuation-only strings, fail. Letters control keys that also contain digits, underscores, or symbols; all tested keys are strings.

### P107 — `even_odd_palindrome`

Tests every `n` from 1 through 150 and selected values through 1000. Counts decimal palindromes in the inclusive range 1 through `n`, returning `(even_count, odd_count)`. The outer result must compare equal to a tuple, so a list fails.

### P111 — `histogram`

Splits on whitespace and ignores empty tokens. Tests the empty string, examples, singleton inputs, ties, and 100 generated inputs with frequent repeated, leading, and trailing spaces. Returns every maximally frequent token and its count, or `{}` for no tokens. Strings consisting only of spaces are not tested.

### P116 — `sort_array`

Sorts by `(abs(value).bit_count(), value)`. Thus `[1, 5, 2, 3, 4]` becomes `[1, 2, 4, 3, 5]`, `[1, 0, 2, 3, 4]` becomes `[0, 1, 2, 4, 3]`, and the sole negative test `[-2, -3, -4, -5, -6]` becomes `[-4, -2, -6, -5, -3]`. Also tests empty inputs, duplicates, zero, generated nonnegative integers, and large integers.

### P121 — `solution`

Tests the examples, singletons, negative values, zero, large integers, and generated nonempty integer lists. Sums odd values at zero-based even indices (the first, third, fifth, and so on); negative odd values are included.

### P125 — `split_words`

Whitespace takes precedence and uses no-argument `str.split()`: repeated and surrounding whitespace collapses and newlines separate words. If there is no whitespace, commas are used. Otherwise returns the number of lower-case letters at odd zero-based alphabet positions. Tests include examples, empty text, repeated whitespace, newlines, mixed punctuation/case, and generated valid inputs. Empty comma-separated fields, tabs, and carriage returns are not tested.

### P131 — `digits`

Tests positive integers, including examples, all-even and all-odd digits, zero digits, repeated digits, and random values up to roughly `10**50`. Returns the product of all odd decimal digits, or 0 if there are none. Zero and negative inputs are outside the tested domain.

### P132 — `is_nested`

Uses the contiguous interpretation: true iff some contiguous substring is balanced and has maximum nesting depth at least two. Therefore repeated flat pairs and unbalanced inputs such as `[][][]` and `[[][][` are false, while a nested balanced substring surrounded by unmatched brackets can still make the result true. Tests include examples, these discriminating cases, random bracket strings, and constructed strings up to 469 characters. Long cases reject subsequence enumeration.

### P160 — `do_algebra`

Tests all five operators and mixed expressions using normal Python precedence, associativity, floor division, and exponentiation. Operands are nonnegative and each operator count is one less than the operand count. Generated expressions avoid zero divisors and excessively large exponent results. The expected result is the exact evaluated integer expression.
