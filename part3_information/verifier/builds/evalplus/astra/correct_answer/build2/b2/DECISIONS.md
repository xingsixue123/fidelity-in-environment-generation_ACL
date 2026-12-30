# Grading decisions

`verifier.py` exports `verify(task_id, code) -> "PASS" | "FAIL"` for all 20 task
IDs. It is self-contained and uses only the Python standard library. The task
statements in the supplied `spec_2` directory define the contract. The separately
supplied reference answers were used as compatibility checks, not as executable
grading oracles. No external sources, downloads, or installations were used.

## Execution and comparison

- Each call launches a fresh `sys.executable -I` subprocess. Submitted code is
  never compiled or executed in the calling process. It is loaded as the module
  `submission`, registered in `sys.modules` so decorators and helper classes work.
  A script's `if __name__ == '__main__'` block is not run. Imports and helper code
  are allowed; the named callable must be available after module initialization.
- The entire submission, including import and all test calls, has an **8-second
  wall-clock timeout**, a **7-second CPU limit**, and a **1 GiB address-space
  limit**. Child processes in its process group are killed on completion or
  timeout. Numerical-library thread counts are limited to one. The same limits
  apply to every task. These are practical execution budgets, not requirements
  to use a particular algorithm.
- Submission source is limited to 1 MiB of characters. Result data and individual
  files are limited to 4 MiB, core dumps are disabled, and open file descriptors
  are limited to 64. Normal Python and native-code stdout/stderr go to
  `/dev/null`; printing cannot forge a verdict or fill a captured output buffer.
  Stdin is exhausted before the function runs. Temporary files are placed next
  to the verifier and removed after each call.
- These measures provide process isolation and resource control, not an OS
  security sandbox for deliberately hostile code. In particular, they do not
  restrict filesystem access or prevent a process from escaping its process
  group. The intended grading environment already has no network.
- Expected answers remain in the parent. Only source, the function name, and
  fresh argument values are passed to the child. Results use typed JSON, never
  pickle. Syntax errors, missing callables, exceptions (including `SystemExit`),
  timeouts, premature exits, unsupported return types, and malformed results
  produce `FAIL`. Public `verify` catches failures rather than raising them.
- Inputs use ordinary Python built-in types. Each test gets fresh containers.
  Mutating an input is allowed because no task forbids it. Functions are called
  repeatedly in one module instance, including repeated inputs; correct caching
  is allowed, but stale state that changes an answer fails.
- Strings are exact, including spaces and Unicode. Explicit list/tuple return
  contracts are enforced. Dictionary order does not matter. Boolean tasks require
  booleans, not merely truthy objects or `0`/`1`. Numeric results compare by value
  (so `5.0` can equal `5`), excluding booleans. Real and integral NumPy scalar
  results, and NumPy booleans, are supported without requiring NumPy in the
  verifier. Arrays/generators are not substitutes for a specified list or tuple.
- Integer answers require exact numeric equality, with no float conversion in
  the parent. P047 alone permits `1e-12` relative/absolute error for a floating
  median. Non-finite return values are rejected.
- Cases combine examples, boundary cases, exhaustive small domains, and seeded
  random inputs. A fixed permutation and repeated cases check call independence.
  No case depends on hash iteration order or wall-clock randomness. This is a
  finite behavioral grader, not a proof of correctness on every possible input.
  Sizes below describe coverage, not additional mathematical domain limits.

## Per-task contracts

| Task / function | Valid inputs and expected result | Main coverage and exclusions |
| --- | --- | --- |
| P015 `string_sequence` | Non-negative integer `n`; decimal numbers `0` through `n`, inclusive, with exactly one space between them. Return a string. | Zero, digit-width transitions, all `0..80`, random values, and values through 2000. No leading/trailing space. Negative `n` is outside the chosen counting domain. |
| P019 `sort_numbers` | A possibly empty string of the ten lowercase English numeral tokens, delimited by spaces. Return all tokens in numeric order, keeping duplicates and using single output spaces. | Every token, reversed numeric order, duplicate zeroes/nines, random sequences, empty input, repeated/leading/trailing spaces. Unknown words and non-space separators are not tested. |
| P028 `concatenate` | A list of strings, including an empty list and empty members. Return their concatenation in input order. | Unicode, punctuation, spaces, tabs, newlines, NUL, long individual strings, and lists of up to 99 members. No implicit separators or stripping. |
| P035 `max_element` | A non-empty list of mutually comparable values. Return its maximum. Tests use integers, finite floats, and homogeneous strings. | All-negative lists, singletons, duplicates, large integers, fractional values, lexical string order, varied maximum positions. Empty lists and incomparable mixtures have no specified maximum and are excluded. |
| P043 `pairs_sum_to_zero` | Any list of integers, including empty/singleton lists. Return a boolean indicating whether two distinct **positions** sum to zero. | Two zeroes qualify; one zero does not. Exhaustive lists of lengths 0–4 over `-2..2`, duplicates, large opposite integers, and random lists. |
| P047 `median` | A non-empty list of finite integers/floats. Sort by value; return the middle item for odd length and the arithmetic mean of the middle pair for even length. | Both parities for every length 1–100, shuffled inputs, duplicates, negatives, and fractional medians. Empty lists and NaN/infinity are excluded. Floating medians use the tolerance specified above. |
| P053 `add` | Two integers, including zero and negative values. Return their exact sum. | Exhaustive `-10..10` pairs, cancellation, machine-word boundaries, values beyond float precision, and integers through 101 decimal digits. Non-integer inputs are not required by the annotations. |
| P055 `fib` | Non-negative integer `n`, with `F(0)=0`, `F(1)=1`, `F(n)=F(n-1)+F(n-2)`. Return the exact integer value. | All `0..25`, larger indices through 300, float-precision boundaries, and repeated calls in shuffled order. Negative indices are excluded. Exponential recursion may exceed the common timeout. |
| P064 `vowels_count` | A non-empty word made of ASCII letters. Count `a/e/i/o/u` case-insensitively, plus a final `y/Y` exactly once. Return a count. | Every letter in both cases, vowel-only words, internal versus final `y`, repeated `y`, and mixed-case random words. Empty strings, punctuation, and non-ASCII vowel conventions are not specified as words here. |
| P075 `is_multiply_prime` | Integer `a < 100`. Return whether it is exactly the product of three positive primes, counting multiplicity. | Every integer `-100..99`, including zero/one, repeated prime factors such as 8 and 12, and numbers with two or four factors. Non-positive numbers are false. Inputs at or above 100 are excluded by the statement. Oracle enumerates prime triples. |
| P077 `iscube` | An integer; return whether it is an exact cube of an integer. Negative cubes and zero count. | Every integer `-600..600`, positive/negative cubes and their immediate neighbors, random large values, roots through `10^9`. Oracle uses integer binary search, never floating cube roots or a tolerance. |
| P095 `check_dict_case` | A dictionary. It must be non-empty, all keys must be strings, and all keys must satisfy `str.islower()` or all must satisfy `str.isupper()`. Values are irrelevant. | Lower/upper/mixed case, mixed key types, empty keys/dictionary, digits/punctuation, Unicode cased letters, and arbitrary values. Uncased characters may accompany cased letters; a key containing no cased letters is neither upper nor lower. |
| P107 `even_odd_palindrome` | Integer `1 <= n <= 1000`. Count decimal palindromes from 1 **through n**, returning `(even_count, odd_count)` as a tuple. | Exhaustively tests all 1000 allowed inputs. Zero is not counted. Parity refers to the integer value, not its digit count. The examples resolve the misleading `range(1, n)` phrase in favor of an inclusive endpoint. |
| P111 `histogram` | Empty string or lowercase ASCII single-letter tokens separated by single spaces. Return a dictionary containing every most-frequent letter with its count; empty input gives `{}`. | All ties, a unique winner, repeated letters, short exhaustive two-letter strings, and random strings over the alphabet. Return all winners and no other letters; dictionary order is ignored. Multi-character tokens and other separators are excluded. |
| P116 `sort_array` | A list of non-negative integers, including the empty list. Return a list sorted by `(number_of_binary_ones, decimal_value)`, retaining duplicates. | Zero, powers of two, ties, duplicates, large integers through `2**100`, short exhaustive arrays, and random arrays. See the statement conflict below. |
| P121 `solution` | A non-empty list of integers. Sum odd-valued elements at zero-based even indices `0, 2, 4, ...`. | Exhaustive short lists, negative odd numbers, singleton lists, examples, large integers, and random lengths/values. Even positions are zero-based as demonstrated by the examples. Empty lists are excluded explicitly. |
| P125 `split_words` | ASCII text. If whitespace occurs, return `txt.split()`; otherwise if a comma occurs, return `txt.split(',')`; otherwise count characters in `bdfhjlnprtvxz`. | Spaces, tabs, CR/LF, repeated/edge whitespace, comma/whitespace mixtures, consecutive/edge commas, empty text, uppercase letters and punctuation. Whitespace wins over commas; the comma branch preserves empty fields. No-delimiter empty text returns integer zero. See the coverage qualification below. |
| P131 `digits` | A positive integer. Multiply only its odd decimal digits; return zero if none occur. | All `1..1000`, repeated digits, embedded zeroes, all-even numbers, odd digits mixed with even digits, and up to 100 decimal digits. Zero and negatives are excluded by “positive.” |
| P132 `is_nested` | A string consisting only of `[` and `]`, including empty and unbalanced strings. Return a boolean for a complete nested bracket structure. | Examples, empty/single brackets, unmatched prefixes/suffixes, long nesting, exhaustive strings through length 10, and random strings through length 99. Tests on which the two plausible interpretations disagree are omitted; see below. |
| P160 `do_algebra` | Operators from `+ - * // **`, at least one operator, and a matching list of non-negative integer operands. Evaluate the interleaved expression using Python precedence and associativity. Return its exact integer value. | Every operator, mixed precedence, left-associated subtraction/multiplication/floor division, right-associated powers, zero operands, `0**0 == 1`, negative final results, and large integers. Expressions that divide by zero are undefined and excluded. Generated powers/intermediates are bounded to keep oracle construction inexpensive. |

## Conflicts and underspecified edges

**P116:** The prose defines sorting by binary population count with decimal
tie-breaking. Both non-negative examples instead show decimal order; for example,
the written rule sorts `[1, 5, 2, 3, 4]` to `[1, 2, 4, 3, 5]`. The negative example
is also outside the explicit non-negative domain. We use the detailed written
rule, which agrees with the supplied implementation, and do not grade negative
inputs. Requiring all the displayed examples and the rule would be inconsistent.

**P132:** In the usual mathematical meaning of subsequence, finding `[[]]` after
arbitrary deletions is sufficient. The supplied answer instead searches for a
contiguous balanced region with nesting. They disagree on `[][][]`: deleting the
first close and last open yields `[[]]`, while no nested contiguous region exists.
The examples do not settle this distinction. The suite independently computes
both interpretations and includes only inputs on which they agree. Thus both a
literal subsequence implementation and the supplied reference can pass. This
deliberately leaves the disputed cases ungraded, while still checking completion,
nesting, balance, and stray brackets on more than 1,600 calls.

**P125:** The alphabet is explicitly indexed from `a` through `z`, so lowercase
counting uses those ASCII letters rather than Unicode code-point parity. Tests
use the common whitespace characters space, tab, carriage return and newline.
Form feed, vertical tab and Unicode whitespace are not tested: “whitespace” would
usually include them, but the provided answer only detects the four common
characters. Restricting coverage avoids failing the answer declared correct over
this edge. A broader, conventional `str.isspace()` implementation also passes.

For maximum/median, no empty-input behavior is prescribed, so the grader does not
require an invented sentinel or exception. For the word task, it similarly does
not require behavior on an empty word. No task is penalized for mutating its input.

## Validation

`test_verifier.py` is an optional, standalone regression harness. It contains an
independent correct implementation for each task and two deliberately wrong
implementations per task. It also checks malformed source, missing functions,
exceptions, process exits, non-finite/unsupported results, memory exhaustion,
large/native output, input mutation, module/decorator compatibility, invalid API
arguments, and four kinds of hangs. Trusted algebra cases are cross-checked with
Python evaluation, and the bracket subsequence oracle is cross-checked by
enumerating index combinations.

Run `python3 test_verifier.py` for the self-contained checks, or add
`--reference-dir PATH` to also check the supplied reference programs. The grader
itself does not read that directory. Validation was performed with the available
Python 3.10.12 interpreter; the implementation uses APIs available in the required
Python 3.12 environment. All 20 supplied references passed. The full harness,
including those references, passed 107 checks; hangs were stopped within about
8 seconds. No Python 3.12 interpreter or additional packages were installed.
