# Grading decisions

The only task authority used was `spec_2/README.md` and the twenty supplied task
files. `verifier.py` is self-contained; it does not need those files at grading
time. It exposes `verify(task_id, code)` and returns exactly `"PASS"` or `"FAIL"`.

## Execution and comparison rules

- Each call starts a fresh `sys.executable` subprocess with `-I -B`, a private
  temporary working directory, and a separate submission module. The source is
  executed once, with `__name__ == "__submission__"`; helpers, imports, module
  state, and extra statements are permitted. The grader never executes submitted
  source in its own process. The named callable must exist after module execution.
- All cases for a task run in the same child. Each call receives fresh input
  objects. Input mutation is permitted, and a few inputs are repeated to check
  behavior after other calls. Printed output is discarded, including direct writes
  to stdout/stderr; it is never interpreted as a verdict.
- The same limits apply separately to **every task**: 10 seconds wall time for the
  whole child, 8 seconds CPU time (9-second hard limit), 1 GiB virtual address
  space, 4 MiB result/file size, and 64 open descriptors. Core dumps are disabled.
  Source is limited to 1,048,576 characters. Numerical-library thread counts are
  set to one. Ordinary successful calls take well under the wall limit.
- The child runs in its own process group, which is killed after completion or
  timeout. Missing functions, invalid source, runtime exceptions, premature exits,
  incomplete output, resource failures, and timeouts fail. Invalid API arguments
  and unknown task IDs also fail. Exceptions reaching `verify` are caught.
  This is process/resource isolation, not an OS sandbox against deliberate hostile
  filesystem or network activity.
- Expected values remain in the parent. Results travel through a bounded regular
  file using tagged JSON data, never pickle or executable representations. The
  parent retains the original file descriptor so pathname replacement cannot
  redirect or block its read. The child must exit successfully and provide exactly
  one valid result per case; exiting with status zero alone is insufficient.
- Strings are exact, including spacing and Unicode. Lists and tuples must have
  the requested container type and order; generators, sets, and NumPy arrays do
  not substitute for lists. Dictionaries must have exactly the expected keys and
  values, with order ignored. Ordinary subclasses such as `Counter` are accepted
  through their contents.
- Predicates require boolean results; `0`/`1` do not substitute for `False`/`True`.
  Other numeric answers use exact mathematical equality, accepting equal integer
  and floating-point values but excluding booleans. Python-compatible NumPy
  integer, real, and boolean scalars are normalized. Only P047's floating-point
  answers allow relative error up to `1e-12`, with zero absolute tolerance. NaN
  and infinity never match a finite expected answer.
- Tests are deterministic, using task-specific private random generators. There
  are **13,690 cases** across the tasks, including repeated cases. Exhaustive small
  domains, all applicable examples, boundary cases, and seeded generated inputs
  are combined. A finite suite is evidence of correctness, not a proof over an
  unbounded domain. Coverage sizes below describe tests, not new mathematical
  restrictions on otherwise valid inputs.

## Per-task interpretation and coverage

| Task and function | Valid domain and expected result | Coverage and decisions |
| --- | --- | --- |
| **P015** `string_sequence` | Non-negative integer `n`; exact single-space-separated decimal integers from zero through `n`. | 72 cases; zero, one, decimal-width transitions, random bounds, and 1,000. No leading/trailing spaces. Negative bounds are outside the interpreted counting domain. |
| **P019** `sort_numbers` | A string of the ten given lowercase numeral names, separated by single ASCII spaces; the empty sequence is allowed. Return the same multiset in numeric order, separated by single spaces. | 217 cases; every numeral, all repeated two-value combinations, ascending/descending inputs, and random duplicates. Unknown words, alternate spellings, and malformed delimiters are not tested. |
| **P028** `concatenate` | Any list of strings, including an empty list and empty strings. Return their concatenation with no inserted characters. | 112 cases; Unicode, combining characters, whitespace, embedded NUL, empty components, random strings, and a 20,000-character result. |
| **P035** `max_element` | A non-empty list of mutually comparable values; return its maximum. The statement imposes no numeric-only restriction. | 148 cases; integers, finite floats, mixed integers/floats, homogeneous strings, tuples, and lists with Python lexicographic ordering. Includes all-negative values, duplicates, large integers, and tiny floats. Empty lists, incomparable mixtures, and NaN are excluded because a maximum is undefined or ambiguous. Exact value comparison. |
| **P043** `pairs_sum_to_zero` | Any list of integers; two **different positions** must sum to zero. | 895 cases; exhaustive lists of lengths 0–4 over -2 through 2, random lists, large integers, and duplicate-heavy lists. `[0]` is false; `[0, 0]` is true. Equal values at different positions remain distinct elements. Boolean result. |
| **P047** `median` | Non-empty lists of finite real numbers. Sort the values, then select the middle value or average the two middle values. | 237 cases; odd/even lengths, unsorted values, repeated values, negatives, fractions, tiny floats, and large integers. Empty lists and NaN/infinity are excluded. Integer expected values remain exact; floating expected values use the shared relative tolerance. |
| **P053** `add` | Two integers, including zero, negatives, and arbitrary-precision values; return their sum. | 328 cases; signed cross-products, cancellation, boundaries near common machine widths, and random values, including integers with over 100 decimal digits. Floats as inputs are outside the annotated domain. |
| **P055** `fib` | Non-negative integer index, with `F(0)=0`, `F(1)=1`, and the usual recurrence. | 40 calls covering 0–25, 28, and 30, with repeated/out-of-order indices. The suite deliberately stays at or below 30 so a simple correct recursive implementation can pass without an unstated efficiency requirement. Negative indices are excluded. Exact numeric result. |
| **P064** `vowels_count` | Non-empty words consisting of ASCII letters. Count `a/e/i/o/u` case-insensitively, plus one if the final character is `y` or `Y`. | 327 cases; every letter in both cases, exhaustive short words over a focused alphabet, internal/final/repeated `y`, and long words. The uppercase example establishes case-insensitive behavior. Empty strings, punctuation, and non-ASCII vowel conventions are not inferred from “a word.” |
| **P075** `is_multiply_prime` | Integers strictly below 100; true precisely for products of three positive primes **counting multiplicity**. | 209 cases; all integers -100 through 99 and additional negative/diagnostic cases. Thus 8, 12, and 27 qualify, while 1, 16, 64, zero, and negatives do not. There is no requirement that the three primes differ. Boolean result. |
| **P077** `iscube` | Any integer, positive, negative, or zero. True iff an integer cube root exists. | 1,164 cases; every value -300 through 300, positive/negative cubes and their near neighbors, random large integers, and roots beyond exact IEEE-754 integer precision. Expected answers use integer arithmetic, not approximate roots. Boolean result. |
| **P095** `check_dict_case` | Any dictionary with ordinary hashable keys; values do not affect the answer. It must be non-empty, and either every key is a lowercase string or every key is an uppercase string. | 713 cases; mixed case, title case, non-string keys, empty/uncased strings, suffix digits/punctuation, Unicode cased and uncased characters, and varying values. “Lowercase/uppercase” follows Python `str.islower`/`str.isupper`: at least one cased character is necessary, while digits and punctuation may accompany cased letters. Boolean result. |
| **P107** `even_odd_palindrome` | Integer `1 <= n <= 1000`. Count decimal palindromes in **1 through n inclusive**, returning `(even_count, odd_count)` as a tuple. | 1,003 calls cover every allowed bound, plus repeats. Parity concerns numeric value, not digit count. Zero is excluded. The explicit “inclusive” wording and examples take precedence over the misleading literal notation `range(1, n)`. |
| **P111** `histogram` | Empty text, or lowercase ASCII single-letter tokens separated by single spaces. Return only the maximally frequent letters and their counts. | 1,203 cases; all ties, unique winners, every letter, exhaustive sequences of up to six tokens over `a/b/c`, and random sequences. Empty input returns `{}`. Multi-letter tokens and alternative delimiters are outside the stated representation. Exact mapping comparison. |
| **P116** `sort_array` | Lists of **non-negative integers**, including an empty list. Sort by the pair `(number of binary one bits, numeric value)`, preserving multiplicities. Return a list. | 453 cases; zero, duplicates, exhaustive small arrays, equal-popcount ties, reversed powers of two, and integers up to 200 bits. **The negative example contradicts the expressly stated domain and does not determine a consistent extension of the rule. Negative inputs are therefore not graded.** Both positive examples are enforced. |
| **P121** `solution` | Non-empty lists of integers. Sum odd values at zero-based even indices. | 889 cases; exhaustive short lists over positive/negative odd/even values and zero, random lists, and large integers. The examples establish zero-based positions. Negative odd values count and may make the sum negative. Empty input is explicitly outside the domain. |
| **P125** `split_words` | Any string. If **any whitespace** exists, return the whitespace split; otherwise if a comma exists, return the comma split; otherwise count occurrences of ASCII lowercase `b,d,...,z`. | 275 cases; ordinary and Unicode whitespace, comma/whitespace precedence, consecutive/edge commas, empty text, digits, uppercase, punctuation, and non-ASCII characters. Whitespace behavior is Python `str.split()` with no separator. Comma splitting preserves empty fields. Odd alphabet order is zero-based, as specified; uppercase and non-ASCII letters do not belong to the given `a`–`z` alphabet. Returns a list in either split branch and a number otherwise. |
| **P131** `digits` | Positive integer `n`. Multiply every occurrence of an odd decimal digit; return zero if none exists. | 2,161 cases; every integer 1–2,000, repeated odd digits, all-even digits, interspersed zero, long decimal representations, and random large integers. Zero and negatives are excluded by “positive.” Exact numeric result. |
| **P132** `is_nested` | Any string containing only `[` and `]`, including empty and unbalanced strings. True iff it has a valid **subsequence**, allowing deletion, with nesting. | 2,163 cases; all bracket strings of lengths 0–10, all examples, long/unbalanced runs, and random strings. Such a subsequence exists exactly when `[[]]` is a subsequence: every nested balanced sequence contains that pattern, and that pattern is itself valid and nested. Therefore `[][]]` and `[][][]` are true even without a nested contiguous substring. Whole-input balance is not required. Boolean result. |
| **P160** `do_algebra` | At least two non-negative integer operands, and exactly one fewer operators from `+`, `-`, `*`, `//`, `**`; the resulting expression must be mathematically defined. | 1,081 cases; all one-operator combinations on operands 0–10 when defined, operator-pair interactions, seeded longer expressions, zero/one, large integers, and exact examples. Use ordinary Python arithmetic precedence: powers before multiplication/floor division before addition/subtraction; powers associate right, the other operations left. `0**0` is 1. Division by zero is excluded. Generated powers/intermediates are bounded to 4,096 bits to avoid resource-sized expressions. Exact numeric result. |

## Validation

`test_verifier.py` contains independently written correct implementations for all
20 tasks and 50 deliberately wrong variants. It also checks return-type errors,
mutation of inputs, dataclass helpers, naive recursive Fibonacci, output noise,
syntax/missing-function/runtime failures, early exits, result-path replacement, unsupported results,
infinite loops, sleeping functions, and recovery after failures. Separate checks
compare the bracket oracle with brute-force subsequence enumeration, the arithmetic
oracle with evaluation of generated trusted expressions, and the cube oracle with
an enumerated cube set.

Validation command: `python3 -m unittest -v test_verifier`. All 11 test groups
passed in about 22 seconds, including intentional CPU and wall-clock timeouts.
`python3 -m py_compile verifier.py test_verifier.py` also passed. The available
local interpreter was Python 3.10.12; the implementation uses APIs compatible with
the specified Python 3.12 environment. NumPy was not installed locally, so its
scalar-normalization paths could not be exercised here. No packages were installed
and no outside task material was consulted.
