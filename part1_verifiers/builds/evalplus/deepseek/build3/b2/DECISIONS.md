# Grader decisions

## General execution and comparison policy

- Every submission is compiled and executed in a fresh subprocess launched with `sys.executable -I -c`; the grader process never executes submitted code.
- The subprocess receives its job over stdin and writes results to a temporary file. Submission stdout and stderr are sent to `/dev/null`.
- The wall-clock limit is 10 seconds. The worker also sets `RLIMIT_CPU` to a soft limit of 8 seconds and a hard limit of 9 seconds. On timeout the whole child process group is killed. Syntax errors, top-level exceptions, missing/non-callable functions, call exceptions, timeouts, nonzero exits, malformed results, and wrong result counts all return `FAIL`.
- Tests are deterministic and embedded in `verifier.py`. Test arguments are transported with type tags so that integer dictionary keys and other Python types survive JSON transport.
- Integers and floats are compared by numeric value, so `3` and `3.0` are equivalent where the expected result is numeric. Booleans are compared strictly as `bool`, strings exactly, lists as lists, tuples as tuples, and dictionaries without regard to insertion order. Container subclasses are read as their base container, and NumPy scalar results are converted through their Python scalar value. A custom object or unsupported return type fails.

## Per-task policy

### P015 (`string_sequence`)

Valid inputs are nonnegative integers. The result is the exact string formed by joining `range(n + 1)` with single spaces. Tests cover `0`, small values, and a larger value.

### P019 (`sort_numbers`)

Valid inputs are nonempty, single-space-delimited sequences of the lowercase words `zero` through `nine`. Ordering is numeric `0..9`; the output is the exact space-delimited string. Duplicate words are allowed. Output is compared exactly.

### P028 (`concatenate`)

Valid inputs are lists of strings, including the empty list and strings containing spaces or empty strings. The result is the exact concatenation with no separator.

### P035 (`max_element`)

Valid inputs are nonempty lists of numeric values (integers or floats). The result is the maximum element. Tests include negatives, duplicates, a singleton, and mixed integer/float values.

### P043 (`pairs_sum_to_zero`)

Valid inputs are lists of integers, including empty lists and duplicates. “Two distinct elements” means two different indices, not two different values; therefore `[0, 0]` is `True`. The result must be a Boolean.

### P047 (`median`)

Valid inputs are nonempty finite lists of numbers. The result is the usual median: the middle element after sorting for odd lengths, and the arithmetic mean of the two middle elements for even lengths. Numeric equality is used, so returning `3` or `3.0` for an odd-length median is accepted.

The second docstring example is arithmetically inconsistent: after sorting `[-10, 4, 6, 1000, 10, 20]`, the middle values are `6` and `10`, whose median is `8.0`, not `15.0`. The grader follows the stated definition of median and expects `8.0` for that input.

### P053 (`add`)

Valid inputs are integers, including zero and negative values. The result is their exact sum.

### P055 (`fib`)

Valid inputs are nonnegative integers. The standard base values are `fib(0) = 0` and `fib(1) = 1`. Tests go through `n = 30`, which accepts both efficient implementations and straightforward exponential recursion within the time limit.

### P064 (`vowels_count`)

Valid inputs are arbitrary strings. Vowel matching is case-insensitive for `a`, `e`, `i`, `o`, `u`. The letter `y`/`Y` counts only when it is the final character. The empty string has count `0`; an internal `y` does not count.

### P075 (`is_multiply_prime`)

Because a product of primes is positive, valid mathematical inputs are positive integers below `100` (`1..99`); `1` is included and is false. The function is true exactly when the input has three prime factors counted with multiplicity, so `8 = 2*2*2` and `12 = 2*2*3` are true. Primes, numbers with fewer than three prime factors, and numbers with four or more prime factors are false. Every value in the valid range is tested.

### P077 (`iscube`)

Valid inputs are any integers, including zero and negative integers. The result is true exactly when the input is `k**3` for some integer `k`. Negative perfect cubes such as `-27` are true. The grader tests both perfect and nearby non-perfect cubes up to large magnitudes.

### P095 (`check_dict_case`)

The input is a dictionary. The empty dictionary is false. A nonempty dictionary is true when every key is a string and either every key satisfies Python’s lowercase-string test or every key satisfies its uppercase-string test. Non-string keys are false. Strings with no cased characters, such as `"123"` or `""`, are neither lowercase nor uppercase and therefore false. Values are irrelevant.

### P107 (`even_odd_palindrome`)

Valid inputs are integers `n` with `1 <= n <= 1000`. The interval is inclusive, `1..n`. The result is the exact tuple `(even_palindrome_count, odd_palindrome_count)`, with parity based on the integer value. Every `n` from `1` through `1000` is tested.

### P111 (`histogram`)

Valid inputs are strings of lowercase letters separated by whitespace; the empty string is allowed. The result is a dictionary containing every letter tied for the maximum frequency. Dictionary comparison ignores key order. Ties, singletons, repeated letters, and the empty string are tested.

### P116 (`sort_array`)

The prose says to sort by the number of one bits, but all three concrete examples, introduced by “It must be implemented like this,” consistently require ordinary ascending numeric order and the first example directly contradicts the binary-popcount rule. I treat those concrete requirements as authoritative: the expected result is `sorted(arr)`, including for negative integers, as in the second example. Tests include arrays where popcount ordering and numeric ordering differ.

### P121 (`solution`)

Valid inputs are nonempty lists of integers. Positions are zero-based, so elements at indices `0, 2, 4, ...` are in even positions. Only values whose integer remainder modulo 2 is nonzero are included, including negative odd values. The result is their exact sum.

### P125 (`split_words`)

Whitespace has priority: if any character in the string is whitespace, the result is the list of whitespace-separated words. Otherwise, if a comma occurs, the result is the list from splitting on commas. Otherwise, the result is an integer count of lowercase letters whose alphabet index with `a = 0` is odd, i.e. `b, d, f, ..., z`. Case and punctuation are otherwise ignored. Returned lists must be lists, and the no-separator case must be an integer.

### P131 (`digits`)

Valid inputs are positive integers. The result is the product of the odd decimal digits, ignoring even digits when at least one odd digit exists. If every digit is even, the result is `0`. Thus `105` gives `5`, and `1010` gives `1`.

### P132 (`is_nested`)

The input contains only `[` and `]`. A nested valid bracket subsequence exists exactly when two opening brackets can be chosen before two closing brackets later in the string, i.e. when `[[ ]]` (with arbitrary gaps) is a subsequence. This is equivalent to a valid bracket subsequence containing a nested pair. All bracket strings of lengths `0..8` are tested exhaustively, plus the examples and longer cases. The result must be Boolean.

### P160 (`do_algebra`)

Inputs obey the stated shape: `len(operator) == len(operand) - 1`, at least one operator, at least two operands, and nonnegative integer operands. Tests avoid division by zero. The expression uses normal Python/mathematical precedence: `**` binds most tightly and is right-associative; `*` and `//` bind next and are left-associative; `+` and `-` are lowest and left-associative. `//` means floor division. The result is an integer. Tests cover all operators, mixed precedence, both associativity rules, zero values, and large integers.
