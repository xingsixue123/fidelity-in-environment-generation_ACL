# Grader decisions

The only task sources used were the supplied `spec_2/README.md`, its twenty
task statements, and the owner's answers in the request. The owner's answers
take precedence over conflicting prose and examples. No external task data,
packages, downloads, or web sources are used. `verifier.py` is self-contained;
`test_verifier.py` is an optional local regression suite.

## Execution and comparison

- `verify(task_id, code)` returns exactly `"PASS"` or `"FAIL"`. Unknown ids,
  malformed arguments, syntax errors, missing/non-callable functions,
  exceptions including `SystemExit`, wrong answers, and timeouts fail.
- Source is compiled and executed exactly as supplied, in a fresh child
  interpreter launched using `sys.executable`. No fences are removed and no
  annotations/imports are supplied. The candidate has its own `__main__`
  module and can define helpers or import installed libraries. Imports inside
  the harness do not populate the candidate's globals.
- Each call uses one child process and a fresh temporary working directory
  next to `verifier.py`. The same function instance handles the cases in order;
  candidate globals may persist between inputs. Inputs are separately decoded
  objects, so mutation of an input is allowed and cannot alter later inputs or
  reference answers. No input-purity check is imposed.
- Comparison is ordinary Python `==`, converted to a truth value. There is no
  exact-type restriction: integer booleans, equal integer/float values,
  `Fraction`, numpy scalars, and equal `Counter`/dict values are accepted by
  their normal equality behavior. Expected tuples are restored as tuples
  after JSON transport, so P107 lists fail. Expected float values additionally
  accept `abs(actual - expected) <= 1e-6`; there is no relative tolerance and
  no tolerance on integer expectations. Exceptions during comparison fail.
- Each input, including evaluation/comparison of its result, has a wall timer
  of `max(4 seconds, 4 * measured reference time)`. The generated references
  are fast enough that this is normally 4 seconds. Startup/input decoding and
  source execution also have 4-second timers. An independent parent deadline
  of 28 seconds covers generation, serialization, and child execution. Thus a
  submission that is cumulatively too slow also fails. Timeout cleanup kills
  the process group, including ordinary descendant processes.
- Child limits are 28 CPU seconds, 1.5 GiB virtual address space, 64 open file
  descriptors, and no core dumps. Common numerical-library thread counts are
  set to one. These limits accommodate the largest specified output (the
  million-element string) and ordinary numpy imports.
- Stdout/stderr are discarded; they cannot be mistaken for a verdict or fill
  captured-output buffers. The worker sends a verdict over a separate pipe,
  and a successful exit status is also required. JSON is used for inputs and
  expectations; no candidate objects are unpickled in the parent. Every error
  and cleanup path in `verify` is caught and converted to `"FAIL"` or ignored
  as appropriate.
- Security scope: this handles ordinary untrusted model-written programs,
  crashes, prints, and hangs; it is not a hostile-code sandbox. The child runs
  under the same OS account and has that account's filesystem capabilities.
  Deliberate frame inspection, filesystem attacks, channel forgery, and
  malicious process/session manipulation are outside scope. In particular,
  the owner's plain-`==` rule is retained even for custom equality methods;
  adding a type whitelist would change that rule. Comparison code runs only
  in the disposable child. No claim of secrecy against malicious code reading
  `verifier.py` is made.

## Test construction

Cases combine explicit boundaries, statement examples where consistent with
the owner's answers, exhaustive small domains, and pseudorandom cases from a
private `random.Random` with a fixed per-task seed. The grader neither uses nor
changes the caller's global RNG state. Cases and expectations are regenerated
for each verification. Passing is evidence on this finite suite, not a proof
for all possible inputs.

All tasks use the execution, equality, and time limits above. Per-task choices
and case counts follow; counts include intentional repeat calls.

| ID / function | Valid inputs and expected behavior | Coverage |
| --- | --- | --- |
| P015 `string_sequence` | Nonnegative integers, 0 through 1,000,000. Produce every decimal integer from 0 through n inclusive, separated by one space, with no padding or trailing space. Zero returns `'0'`; negatives are excluded. | 36 cases, including 1,000,000, small consecutive n, and decimal-width boundaries. |
| P019 `sort_numbers` | Empty string or the ten lowercase number words separated by single spaces, without leading/trailing spaces. Sort by numeric value and preserve all duplicates. Empty input returns `''`. | 195 cases: all single words, reverse numeric order, duplicates, and random sequences up to 100 words. |
| P028 `concatenate` | Lists of arbitrary strings, including an empty list, empty elements, Unicode, whitespace, and control characters. Concatenate in original order without separators or normalization. | 168 cases, including repeated strings and a 160,000-character result. |
| P035 `max_element` | Nonempty finite numeric lists. Return the largest value. Integers, all-float lists, and mixed int/float lists are included; empty lists, strings, NaN, and infinity are excluded. | 342 cases, including 230 generated all-float lists, singleton/negative/repeated maxima, and large-magnitude integers. |
| P043 `pairs_sum_to_zero` | Integer lists, including empty and singleton lists. The pair must use distinct positions. Two zeros qualify; one zero alone does not. | 941 cases: all lists of lengths 0–4 over -2…2, explicit zero cases, signed large integers, and random lists with planted pairs. |
| P047 `median` | Nonempty finite numeric lists. Sort numerically; select the middle for odd length and the true arithmetic mean of the two middle values for even length. Types need not match. | 301 cases, including 150 generated float lists, mixed values, repeated elements, negative fractional means, and unsorted inputs. |
| P053 `add` | Integers of either sign, including zero, booleans, and magnitudes through about 10^29. Sum exactly; no float inputs. | 254 cases, including bool+bool, cancellation, 2^53 and 2^63 boundaries, and large exact sums. |
| P055 `fib` | All integers 0…86 plus `False` and `True`. F(0)=0, F(1)=1, with exact integer expectations. In particular F(86)=420196140727489673. | 93 cases. The n=86 case occurs early to reject exponential recursion promptly; the complete range also rejects inexact Binet results. |
| P064 `vowels_count` | Empty string or ASCII letters in either case. Count a/e/i/o/u case-insensitively; count y/Y only as the final character. Empty input returns zero. No punctuation, whitespace, or non-ASCII inputs. | 326 cases, including every single letter in both cases, internal/terminal y variants, and random words with many terminal y/Y cases. |
| P075 `is_multiply_prime` | Integers -102…99. Exactly three prime factors counted with multiplicity; all nonpositive inputs and 1 are false. Repeated factors qualify (8, 12, 18, 20, 45, 98, 99). No inputs at or above 100. | 210 cases, covering the entire interval and explicit repeated-prime examples. |
| P077 `iscube` | Signed integers with absolute value below 10^26. True exactly for integer cubes, including 0 and negative cubes. No gigantic values beyond the owner's range. | 257 cases, including 70 negative inputs, roots up to 464,158,882, adjacent noncubes, random noncubes, and a large cube early. The reference uses integer binary search; rounded float-root solutions remain acceptable at these magnitudes. |
| P095 `check_dict_case` | Dictionaries whose tested keys are all strings. Require a nonempty dict and either every key `.islower()` or every key `.isupper()`. Uncased keys such as `''`, digits, and punctuation fail. Digits/symbols inside otherwise cased keys are allowed. Values are irrelevant. | 200 cases, including lowercase/uppercase/mixed/title case, empty/uncased keys, decorated keys, Unicode cased letters, and arbitrary values. The nonstring-key example is excluded per the owner's clarification. |
| P107 `even_odd_palindrome` | Integers 1…1000. Count decimal palindromes in [1,n], inclusive; exclude zero. Return the tuple (even count, odd count). A list does not compare equal to that tuple. | 1,008 cases, covering every valid n plus explicit inclusive-boundary examples. |
| P111 `histogram` | Empty string or space-separated single lowercase ASCII letters, allowing repeated/leading/trailing spaces. Ignore empty tokens. Return every letter tied for the maximum count and its count; empty input returns `{}`. Whitespace-only nonempty input is excluded. | 273 cases, heavily using repeated spaces, ties, unique modes, and all letters. Dict order is irrelevant. |
| P116 `sort_array` | Nonnegative integer arrays, plus exactly the owner's negative case `[-2,-3,-4,-5,-6]`. Sort by the number of 1-bits in the absolute value, then by ascending signed value. Empty arrays and duplicates are valid. | 229 cases. Corrected examples return `[1,2,4,3,5]`, `[0,1,2,4,3]`, and `[-4,-2,-6,-5,-3]`. Generated cases exercise ties, powers of two, zero, and up to 60-bit integers. Plain ascending and two's-complement sorting fail. |
| P121 `solution` | Nonempty lists of signed integers. Sum odd-valued elements at zero-based even indices (0,2,4,…). Negative odd values count. | 908 cases, including exhaustive lengths 1–4 over a mixed parity/sign alphabet and longer random lists. |
| P125 `split_words` | Strings with spaces/newlines, comma-separated pieces, or no separators. Any whitespace takes priority and uses `str.split()` semantics. Otherwise split on commas, retaining pieces. Otherwise count lowercase ASCII letters with odd zero-based alphabet index (b,d,…,z). Empty string returns 0. | 265 cases: repeated/leading/trailing whitespace, newline separators, whitespace-only strings, mixed comma/space priority, uppercase/digit/punctuation distractions. Tabs/carriage returns and empty comma pieces are deliberately excluded per the owner. |
| P131 `digits` | Positive integers. Multiply every occurrence of an odd decimal digit; even digits, including 0, do not contribute. Return 0 when no odd digit exists. Zero and negative input integers are excluded by the statement. | 1,168 cases, including 1…999, even-only numbers, zeros between odd digits, repeated odd digits, and numbers through 10^29. |
| P132 `is_nested` | Square-bracket strings, including empty, through length 469. True iff some contiguous balanced substring has maximum depth at least two. The whole input need not be balanced; flat balanced sequences are false. | 1,221 cases: exhaustive lengths 0–9 except the specifically excluded `[][]]`, explicit `[[][][` and `[][][]` false cases, and 180 generated strings longer than 300. Unmatched prefixes/suffixes and long false cases distinguish nesting from depth-only and subsequence tests. |
| P160 `do_algebra` | Lists with at least one operator, one more operand than operators, nonnegative integer operands, and operators `+`, `-`, `*`, `//`, `**`. Use Python arithmetic precedence, left associativity for subtraction/division, and right associativity for exponentiation. `0**0` is 1. | 781 cases: all valid single operations on 0…5, precedence/associativity examples, and generated expressions with up to five operators and operands 0…9. Undefined division by zero and impractically large exponent towers are excluded. Generation limits individual exponent values to 100 and estimated power sizes to 4096 bits. An independent recursive-descent reference avoids candidate-dependent evaluation. |

## Validation

The local interpreter available for validation is Python 3.10.12; the target is
Python 3.12. The implementation uses standard-library APIs supported by both.
Numpy is not installed locally, so a numpy-specific acceptance check cannot be
run here; numpy outputs use ordinary equality in the worker and do not need
special serialization or conversion.

Run `python3 test_verifier.py` for the regression suite. It exercises independently
written correct solutions for all 20 tasks, wrong solutions for every task,
strict source handling, missing functions, exceptions, equality/tolerance,
stray prints, process isolation, and hanging/slow implementations. It also
cross-checks every bracket case against a stack recognizer, every algebra case
against Python evaluation, small signed cube inputs against enumerated cubes,
and the owner's large Fibonacci value and input-domain limits.

Validation result: all regression groups passed. All 20 correct solutions
passed and all 36 deliberately wrong solutions failed. Five slow/hanging
programs were rejected by the approximately 4-second input/startup timers;
a program that disabled its alarm was stopped by the independent 28-second
parent deadline. There are 9,176 generated cases across the twenty tasks.
No temporary grader directories remained after validation.
