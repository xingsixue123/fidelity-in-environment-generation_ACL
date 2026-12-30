# Grader decisions

The only task specifications used were `README.md` and the twenty files in the
supplied `spec_2/tasks` directory. `verifier.py` is self-contained and exposes
`verify(task_id, code) -> "PASS" | "FAIL"`; it needs no task files at grading time.

## Execution, comparison, and coverage

- Each call launches one fresh `sys.executable -I` subprocess. Source is compiled
  and executed there, with `__name__ = "__submission__"`, then the named callable
  is invoked on every case. Helpers, imports, decorators, and extra top-level
  code are permitted. Main-guarded command-line drivers are skipped. Standard
  input is exhausted before the submission runs; these are function tasks.
- All tasks use the same limits: **12 seconds wall time**, **10 CPU seconds**
  (11-second hard limit), **1.5 GiB address space**, **8 MiB per output file**,
  and **64 open descriptors**. Core dumps are disabled. Numeric library thread
  counts are set to one. Imports and all calls share these limits. A timed-out
  process group is killed, and background processes in that group are also
  killed after normal completion. Ordinary grading takes a fraction of a
  second on the development machine; timeout checks take about 12 seconds.
- The source never executes in the parent. Expected answers remain in the
  parent. Child stdout/stderr go to `/dev/null`; a separate anonymous file
  carries tagged JSON results. Printed `PASS` or JSON is not a verdict. No
  pickle or evaluation of returned text is used. Missing functions, syntax or
  runtime errors, unsupported results, early exits, malformed messages,
  resource failures, and internal grading exceptions produce `FAIL`.
- Worker files are created in a temporary directory beside `verifier.py` and
  removed afterward. That directory must be writable. Submissions receive
  newly decoded argument objects for each invocation. Input mutation is
  allowed; neither preservation of input nor purity is required. Submission
  globals persist across cases within one call, but not across `verify` calls.
- Strings compare exactly, including whitespace and Unicode. Booleans must be
  Boolean results, not integers or truthy objects. Numeric results exclude
  booleans: integer expectations require exact numeric equality, so `5.0` may
  stand for `5`, but a rounded large integer may not. Floating-point median
  expectations allow relative/absolute error of `1e-12`; nonfinite values fail.
  Ordinary real numeric scalars, including NumPy integers/floats/booleans, are
  normalized in the worker. Lists and tuples remain distinct and compare in
  order. Dictionaries compare by keys and recursively compared values,
  independent of insertion order. Containers must have the requested form;
  iterators, sets, NumPy arrays, and stringified answers are not substitutes.
- Generated cases use a fixed per-task seed, plus explicit boundaries and
  exhaustive small domains. Each task's order is deterministically shuffled.
  There are **21,780 cases across the 20 tasks**. Only the selected task runs.
  There is no candidate-source pattern matching. A finite suite is evidence
  of correctness, not a proof for every possible input or protection against
  a deliberately hard-coded copy of the suite.
- The isolation handles buggy model-written programs, including loops, output,
  exceptions, and excessive allocations. It is **not an OS security sandbox**
  against deliberately hostile filesystem access, process escape, or interpreter
  introspection. Python packages available in the grading environment may be
  imported; the grader itself requires only the standard library.

## Per-task contracts

The execution limits above apply to every row below. “Integers” excludes Boolean
inputs. Unless a finite domain is stated, test sizes are coverage choices, not
additional mathematical restrictions on the task.

| Task / function | Valid inputs and intended result | Comparison and coverage |
| --- | --- | --- |
| **P015** `string_sequence` | Non-negative integer `n`. Produce decimal representations of every integer from 0 through `n`, inclusive, with exactly one ASCII space between them and no edge spaces. Negative inputs are excluded because the described ascending sequence has no specified negative case. | Exact string; 167 cases, every `n` from 0 through 160 and boundaries through 2048. Includes multi-digit values and `n = 0`. |
| **P019** `sort_numbers` | Strings of the ten lowercase English numeral tokens, delimited by ASCII spaces. Empty input and repeated/edge spaces are allowed. Sort by numeric value, preserve duplicates, and normalize separators to one space. Misspellings, uppercase tokens, tabs, and punctuation are outside this task's chosen domain. | Exact string; 314 cases covering every ordered pair, all token values, repeats, reversed input, spacing, and randomized sequences. |
| **P028** `concatenate` | Any list of strings, including empty lists/strings, Unicode, whitespace, and embedded NUL characters. Concatenate in original order without separators or trimming. | Exact string; 189 cases, including 1,000 fragments, a long fragment, and randomized text. |
| **P035** `max_element` | Non-empty lists of mutually orderable values. Numeric cases use finite integers/floats, including negative and large values. Since the statement does not restrict element types, also test strings, Boolean values, and lexicographically comparable lists/tuples of integers. Empty lists, NaN, complex numbers, and mutually incomparable mixtures are excluded. | Return a maximum value, using the recursive equality rules above; identity and index are irrelevant. 537 cases, exhaustive small numeric lists, negative-only lists, ties, different maximum positions, and nonnumeric ordered values. |
| **P043** `pairs_sum_to_zero` | Lists of integers, including empty lists. “Two distinct elements” means two distinct **positions**. Thus `[0]` is false and `[0, 0]` is true. Opposite nonzero values qualify regardless of other elements. | Boolean; 974 cases, exhaustive lists of length 0–4 over `{-2,-1,0,1,2}`, large integers, duplicate signs, and randomized pairs/non-pairs. Oracle enumerates index pairs. |
| **P047** `median` | Non-empty lists of finite real numbers. Sort by numeric value; take the central value for odd lengths and the arithmetic mean of the two central values for even lengths. Empty lists and nonfinite values are excluded. | Numeric, with the stated float tolerance; 553 cases, exhaustive small lists, unsorted data, even/odd lengths, fractions, repeated values, negative values, and large odd-length integer medians that must remain exact. |
| **P053** `add` | Arbitrary signed integer arguments, including zero. Return their exact sum. Integer annotations define the tested input domain; non-integer inputs are excluded. | Exact numeric result; 690 cases, all pairs in `[-10,10]`, cancellation, signed/large boundaries through 101 decimal digits, and random large integers. |
| **P055** `fib` | Non-negative integer `n`, using `F(0)=0`, `F(1)=1`, and `F(n)=F(n-1)+F(n-2)`. The examples fix the indexing; the usual zero case completes it. Negative indices are excluded. | Exact numeric result; 43 cases, all indices 0–30, selected larger indices through 300, and repeated inputs. Large values reject floating approximations; exponential implementations can exceed the common time limit. |
| **P064** `vowels_count` | Word strings; include the empty string as zero. Count `a/e/i/o/u` case-insensitively, plus exactly one extra vowel if the last character is `y` or `Y`. Earlier occurrences of `y` are consonants. Accented letters are not implicitly transliterated into the specified vowels. | Exact numeric count; 957 cases, exhaustive short words over `a/e/y/Y/b`, both cases, repeated/final/interior `y`, and random words. |
| **P075** `is_multiply_prime` | Integers strictly less than 100. The statement gives no lower bound, so zero and negatives are included and false. Prime factors are positive primes and **may repeat**; exactly three factors counted with multiplicity are required. For example, 8 and 12 are true, 16 and 49 false. | Boolean; 202 cases, every integer from -100 through 99 plus large negatives. Oracle explicitly constructs all three-prime products below 100. |
| **P077** `iscube` | Any signed integer, including zero. True exactly when an integer cube equals the input; negative cubes qualify. There is no floating-point tolerance or size restriction in the statement. | Boolean; 4,971 cases, all integers -1000 through 1000, cubes and near-cubes on both sides of zero, roots as large as `10**30`, and random large values. Oracle uses integer binary search, avoiding floating roots. |
| **P095** `check_dict_case` | Any dictionary. It must be non-empty, every key must be a string, and either every key satisfies Python `str.islower()` or every key satisfies `str.isupper()`. Each key needs a cased character: `""`, `"123"`, and `"中"` fail. Uncased characters may accompany cased letters, as in `"a1"`. Unicode casing follows Python. Values have no effect. | Boolean; 823 cases, exhaustive key combinations up to size three from a mixed pool, lowercase/uppercase/mixed case, Unicode, empty/uncased strings, non-string keys, arbitrary values, and randomized dictionaries. |
| **P107** `even_odd_palindrome` | Integer `1 <= n <= 1000`. Count decimal integer palindromes in **1 through n inclusive**, as the examples explicitly require. Zero is excluded. “Even/odd” refers to numeric parity, not digit count. | A **tuple** `(even_count, odd_count)` with exact numeric entries. All 1,000 valid inputs are tested. The oracle accumulates a prefix count. |
| **P111** `histogram` | ASCII lowercase single-letter tokens separated by ASCII spaces. Empty and repeated/edge-space strings are allowed. Return every token tied for the greatest frequency and its count; no other keys. Empty input yields `{}`. Multi-letter words and uppercase tokens are excluded. | Dictionary with exact numeric counts; 1,282 cases, all token sequences over `a/b/c` through length six, ties, non-ties, all letters, spacing, and long repeats. |
| **P116** `sort_array` | Lists of **non-negative integers**, including an empty list. Sort ascending by `(number of binary 1 bits, numeric value)`, preserving duplicates. See the contradiction decision below. | List with exact numeric elements in order; 467 cases, exhaustive short lists, powers of two, ties, duplicates, zeros, and large integers through 180 bits. |
| **P121** `solution` | Non-empty integer lists. Sum odd-valued elements at **zero-based even indices**. The examples establish zero-based indexing. Negative odd numbers count, and neither duplicates nor odd values at other positions change the rule. Empty lists are excluded by the statement. | Exact numeric sum; 965 cases, exhaustive short lists, both parities of index/value, negative odd values, cancellation, and large integers. |
| **P125** `split_words` | Any string. If **any Python whitespace** occurs (`str.isspace()`), use whitespace splitting: collapse runs, omit empty words, and leave commas attached to tokens. Otherwise, if a comma occurs, split on literal commas and retain empty fields. Otherwise count occurrences of ASCII `b,d,f,...,z` (zero-based odd alphabet indices). Uppercase/non-ASCII characters do not contribute to that last count. Empty input returns 0. | List of exact strings for the split branches, exact numeric count otherwise. 587 cases cover branch precedence, tabs/newlines/control and Unicode whitespace, repeated commas/empty fields, repeated letters, case, and randomized text. |
| **P131** `digits` | Positive integer `n`. Multiply all odd decimal digits, including repeated occurrences. Even digits, including zero, are ignored. Return zero if no odd digit occurs. Zero and negative inputs are excluded by “positive.” | Exact numeric product; 728 cases, every `n` from 1 through 500, even-only digits, interior zeros, repeated odd digits, and numbers up to 121 digits. |
| **P132** `is_nested` | Strings consisting only of `[` and `]`, including empty or unbalanced strings. A subsequence may omit characters while retaining their order. A valid bracket subsequence with nesting exists **iff `[[]]` is a subsequence**. Consequently `[][][]` is true, `[][]` is false, and unmatched surrounding characters do not invalidate an existing witness. Whole-input balance and substring adjacency are not required. | Boolean; 2,236 cases, all bracket strings of lengths 0–10, all supplied examples, long/reversed runs, and randomized unbalanced strings. Oracle scans for the four-symbol witness. |
| **P160** `do_algebra` | Two lists with one or more operators and exactly one more operand. Operands are non-negative integers. Operators are `+`, `-`, `*`, `//`, `**`. Evaluate the interleaved expression using Python precedence: power, then multiplication/floor division, then addition/subtraction; power associates right, the others left. Negative final results are allowed. Undefined division-by-zero expressions are excluded. `0**0` is 1. | Exact numeric result; 4,095 cases, exhaustive one-operator combinations with operands 0–10, two-operator combinations with operands 0–4 where bounded/defined, explicit precedence/associativity examples, big integers, and random chains. Oracle uses a precedence stack rather than `eval`. Generated expressions are limited to 4,096-bit intermediate results and exponent 256 for bases above 1, to avoid infeasible test inputs. |

## P116's contradictory examples

The prose requires binary-population-count sorting and restricts the input to
non-negative integers. All three displayed examples instead look numerically
sorted, and the second example contains negative integers. There is no single
ordering that satisfies both the general rule and those examples.

I treat the explicit descriptive rule and stated non-negative domain as the
contract. Thus `[1, 5, 2, 3, 4]` must produce **`[1, 2, 4, 3, 5]`**, and
`[1, 0, 2, 3, 4]` must produce **`[0, 1, 2, 4, 3]`**. Negative arrays are not
tested, and plain numerical sorting fails. This intentionally resolves the
contradiction in favor of the algorithm described in words. A programmer who
follows only the contradictory examples can therefore fail this grader; that
ambiguity cannot be eliminated without correcting the supplied statement.

## Validation performed

`test_verifier.py` contains independent correct implementations for all twenty
tasks and **61 deliberately wrong implementations** covering off-by-one errors,
incorrect ordering, missing ties, lost duplicates, floating-point shortcuts,
wrong precedence, and the documented semantic boundaries. All correct fixtures
pass and all mutants fail.

The suite also checks malformed source, missing/non-callable functions,
exceptions, early process exit, wrong return types, Boolean-for-number answers,
NaN/infinity, excessive allocation, cyclic results, noisy stdout/stderr,
in-place mutation, repeated verification, invalid API arguments, top-level
loops, function-level loops, and sleeping submissions. The three timeout
scenarios run concurrently and are required to finish within 30 seconds.

Executed with the available **Python 3.10.12** using
`python3 -m unittest -v test_verifier`: **all six test groups passed in 14.464 s**.
The implementation uses standard-library interfaces supported by Python 3.12;
Python 3.12 and NumPy were not installed locally, so those environments were not
directly exercised. No packages were downloaded or installed.
