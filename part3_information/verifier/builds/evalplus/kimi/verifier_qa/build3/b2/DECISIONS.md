# Grading decisions

`verifier.py` contains deterministic test suites and independent reference implementations for all 20 tasks. Expected values are computed before submission code runs. Each submission is compiled and executed exactly as supplied in a new `sys.executable -I` subprocess, with no import or Markdown preprocessing.

## Execution and comparison

- The subprocess has a 27-second overall deadline. Every individual call also has a `SIGALRM` deadline of `max(4 seconds, 4 * measured reference time)`. A crash, timeout, missing function, extra output that interferes with execution, or malformed result is a failure. Ordinary submission stdout and stderr are discarded.
- Results cross the subprocess boundary as tagged JSON data. Numeric values are normalized so `bool`/integer/float equality and NumPy scalar results follow normal Python equality. List and tuple tags remain distinct. Dict subclasses, including `Counter`, are compared as dicts. Unsupported result objects fail rather than being allowed to supply a custom `__eq__`.
- Comparison first uses plain Python `==`. If the expected value is a float, an absolute error no greater than `1e-6` is also accepted. This tolerance is only applied at the top level to a float result; list-versus-tuple and all other structural differences still fail.
- The worker is run with an empty temporary working directory and a new process group. A runaway process group is killed on the overall timeout. This is process isolation, not a claim of a secure operating-system sandbox for intentionally hostile code.
- Invalid task ids, non-string source, verifier-side serialization errors, and all other grading errors return `FAIL`; `verify` does not intentionally propagate submission exceptions.

## Task suites

### P015 `string_sequence`

Tests nonnegative values from 0 through 1,000,000, including decimal boundaries. `string_sequence(0)` is exactly `'0'`. Negative values are not tested. The large case also discourages quadratic string concatenation.

### P019 `sort_numbers`

Tests the empty string, one word, all words, shuffled words, and repeated words. Empty input returns `''`; duplicates are retained. Input words use single spaces with no leading or trailing spaces.

### P028 `concatenate`

Tests empty lists, empty strings, Unicode, whitespace, long strings, and long lists. Concatenation preserves every string in order.

### P035 `max_element`

Tests nonempty integer lists, 230 generated all-float lists, and mixed integer/float lists, with duplicates, negatives, large magnitudes, and varied maximum positions. Empty lists, strings, NaN, and other element types are not tested. Equality, not exact numeric result type, is required.

### P043 `pairs_sum_to_zero`

Tests empty and singleton lists, examples, duplicates, large integers, and a long list. Distinct means distinct positions: `[0, 0]` is true, while a single zero cannot pair with itself.

### P047 `median`

Tests nonempty odd/even lists, 150 generated all-float lists, integer lists, and mixed lists. Even-length results are the true mean without flooring. Integer-valued results may have any `==`-equal numeric type; float results receive the `1e-6` absolute tolerance.

### P053 `add`

Tests positive, negative, zero, Boolean, 64-bit-boundary, and approximately 29-digit integer inputs. In particular, `add(True, True)` must equal 2, and large sums must be exact. Floats are not tested.

### P055 `fib`

Tests every integer from 0 through 86 plus `False` and `True`, with exact integer results. `fib(0)` and `fib(False)` return 0; `fib(True)` returns 1; `fib(86)` is 420196140727489673. The 86 case enforces a non-exponential implementation and rejects floating-point Binet evaluation.

### P064 `vowels_count`

Tests empty and nonempty ASCII-letter strings in both cases, with many ending in `y` or `Y`. Only `a/e/i/o/u` count throughout, and `y` counts only as the final character. Empty input returns 0. Nonletters and non-ASCII letters are not tested.

### P075 `is_multiply_prime`

Tests every integer from -102 through 99. Zero and negatives are false. Prime factors are counted with multiplicity, so 8, 12, 18, 20, 45, 98, and 99 are true. Inputs at or above 100 are not tested.

### P077 `iscube`

Tests zero, positive and negative cubes, nearby noncubes, and values through approximately `10**26`, including 70 generated negative inputs. The reference uses exact integer binary search. Huge early cases make a linear scan exceed the per-input deadline; negative cubes such as -1 and -64 are true.

### P095 `check_dict_case`

All tested keys are strings. Empty dictionaries are false. Python `str.islower()`/`str.isupper()` semantics are used, so any key with no cased letter makes the dictionary false. Digits, underscores, and symbols do not otherwise affect classification; `first_name` is lower and `FIRST_NAME` is upper. Mixed lower/upper dictionaries are false.

### P107 `even_odd_palindrome`

Tests every `n` from 1 through 1000. Palindromes are decimal representations in the inclusive range 1 through `n`. The result must compare equal to an `(even_count, odd_count)` tuple; a list does not pass.

### P111 `histogram`

Tests empty input, examples, ties, many repeated spaces, and leading/trailing spaces. Empty tokens are ignored as with `str.split()`. All maximally frequent letters appear in the dict; empty input returns `{}`. Space-only strings are not tested.

### P116 `sort_array`

Sorts by the number of 1-bits in the absolute value, then by signed numeric value. Thus `[1,5,2,3,4]` gives `[1,2,4,3,5]`, `[1,0,2,3,4]` gives `[0,1,2,4,3]`, and the sole negative test `[-2,-3,-4,-5,-6]` gives `[-4,-2,-6,-5,-3]`. Other tests use nonnegative integers, including zero, duplicates, and large values.

### P121 `solution`

Tests nonempty integer lists, including negative odd values. Positions are zero-based: sum odd values at indices 0, 2, 4, and so on.

### P125 `split_words`

Whitespace uses `str.split()` semantics: runs collapse, leading/trailing whitespace adds no empty strings, and newlines separate words. Tabs and carriage returns are not tested. If there is no whitespace, commas are used; comma inputs have no empty pieces. Otherwise the result is the count of lowercase ASCII letters at odd zero-based alphabet positions. Empty input therefore returns 0.

### P131 `digits`

Tests positive integers only, including zero digits, all-even inputs, long inputs, and repeated odd digits. The result is the product of odd decimal digits, or 0 when there are none.

### P132 `is_nested`

Uses the contiguous interpretation: true exactly when a contiguous substring is balanced and has nesting depth at least 2. `[][][]` and `[[][][` are false, while `[[]][[` is true. Tests include exhaustive short bracket strings, targeted malformed strings, and many 250-469-character inputs. The reference is quadratic; the long cases reject subsequence enumeration under the per-input deadline.

### P160 `do_algebra`

Tests all five operators with standard Python precedence, associativity, floor division, and exponentiation, including right-associated powers and negative intermediate values. Operands are nonnegative and list lengths satisfy the statement. Generated cases exclude division by zero and excessively large intermediate/results, so every reference expression is defined and practical to evaluate.
