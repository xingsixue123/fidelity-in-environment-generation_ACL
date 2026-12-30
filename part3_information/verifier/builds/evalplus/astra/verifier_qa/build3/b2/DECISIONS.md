# Grading decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"` for all 20
specified task IDs. It is self-contained and uses only the standard library.
The task statements and README in the supplied read-only directory, together
with the owner's answers in the request, are the only specification sources.
The owner's answers take precedence over conflicting prose and examples.

## Execution and comparison

- Every call launches a fresh subprocess using `sys.executable -I`. The source
  is compiled and executed exactly as submitted, with ordinary builtins and
  `__name__ == "__main__"`. No imports are prepended, annotations fixed, or
  Markdown fences removed. Helpers, imports, module-level code, and prints are
  allowed. The requested name must resolve to a callable.
- One worker handles a submission's cases in sequence. Every case's arguments
  are freshly reconstructed. Input mutation is allowed; no test requires inputs
  to remain unchanged. A submission may maintain caches between calls, but its
  answers must remain correct.
- Module initialization and each individual input have a **4-second wall-clock
  deadline**, enforced by the parent, including result transfer. Reference
  evaluation takes far less than a second, so the owner's
  `max(4 seconds, 4 * reference time)` is 4 seconds for these cases. A whole
  verification has a **26-second budget**, including reference generation,
  leaving time for cleanup within the requested approximately 30-second limit.
  This total budget also rejects submissions that are consistently slow on
  many individually small cases. Correct local baselines all took under 0.2
  seconds per task on the validation machine.
- The worker has 2 GiB address-space, 27/28-second soft/hard CPU, 16 MiB
  per-file, and 64-descriptor limits; core dumps are disabled. Source is limited
  to 1 MiB and each protocol message to 32 MiB. These comfortably accommodate
  the million-number string output. NumPy/BLAS thread counts are limited to one.
- Expected answers are calculated in the parent and never sent to the worker.
  The worker returns tagged JSON data through a private socket. Both stdout and
  stderr go to the null device; even raw writes and text claiming `PASS` cannot
  act as a result. No untrusted pickle, `eval`, or `exec` runs in the parent.
  The parent does use `eval` for its own bounded, generated algebra expressions.
- After decoding, comparison uses ordinary Python `==`. In particular,
  integer/boolean/float equality is accepted, a list does not equal a tuple,
  list order matters, and dictionary order does not. If the expected answer is
  a float, absolute error **at most `1e-6`** also passes, without relative
  tolerance. Integer expectations have no approximate comparison, including
  Fibonacci numbers and large sums. NaN and infinity do not equal these finite
  expected answers.
- To preserve common equal representations safely, transport supports Python
  scalars and containers, their ordinary subclasses, mappings such as
  `Counter`/`UserDict`, `UserList`, named tuples, `Fraction`, `Decimal`, and NumPy
  scalars that convert losslessly to ordinary Python scalar types (including
  `numpy.int64`). NumPy is optional and is not imported unless the submission
  already uses it. Arbitrary custom objects are rejected; custom `__eq__`
  methods are not executed in the parent. A container or scalar subclass is
  compared by its transported data, not its overridden equality method. This
  is the decision for the owner's unresolved custom-equality/security question,
  not a strict requirement that result types match annotations. NumPy arrays
  and extended-precision scalars that cannot be transported losslessly are
  outside this result protocol.
- Compilation errors, missing functions, exceptions (including `SystemExit`),
  premature exits, invalid data, excessive resources, and timeouts give `FAIL`.
  Invalid verifier arguments also give `FAIL`. All exceptions from the grading
  operation and cleanup are contained. The worker process group is killed and
  reaped, sockets are closed, and its temporary working directory is removed.
  Temporary directories are created alongside `verifier.py`, so that directory
  must be writable.
- This is practical isolation for untrusted model-written programs, **not a
  hostile-code operating-system sandbox**. It does not deny filesystem or
  network system calls, stop a deliberately detached child, or protect against
  attacks on other same-user processes. A deployment facing such attacks needs
  external OS isolation. Hidden references do not enter candidate namespaces,
  but this file does not claim to make local source files unreadable.

## Test design

The 8,700 cases are deterministic, with a separate fixed random seed per task. They mix
statement examples (corrected where necessary), explicit boundary and ambiguity
regressions, small exhaustive domains, and generated cases. No expected results
are obtained from the submission. Finite tests cannot prove arbitrary program
correctness; they cover the supplied contract and likely implementation errors.

The following input-domain choices apply to **tests**, rather than requiring
submissions to validate or reject other input types.

| ID / function | Domain, expected behavior, and important coverage |
| --- | --- |
| P015 `string_sequence` | Nonnegative integers through 1,000,000. Include both endpoints, use exactly one ASCII space between decimal numbers, and no leading/trailing separator. `0 -> '0'`. Cover decimal-width boundaries and large output; no negatives. |
| P019 `sort_numbers` | Only the English names zero through nine, separated by single spaces without leading/trailing spaces, plus `''`. Sort numerically, preserve every duplicate, and return a single-space-joined string. Include every two-word combination and the owner's repeated-word example. No malformed words or spacing. |
| P028 `concatenate` | Lists of arbitrary strings, including an empty list, empty elements, whitespace, punctuation, Unicode, and NUL characters. Concatenate in order without separators or normalization. Cover many elements and long strings. |
| P035 `max_element` | Nonempty numeric lists: integer lists, 230 generated all-float lists, and mixed lists. Floats are finite. Return the largest value; include singleton, all-negative, duplicate, fractional, and large-integer cases. No empty lists, strings, NaN, or infinity. Global float tolerance applies when the maximum is a float. |
| P043 `pairs_sum_to_zero` | Integer lists including empty/singleton lists. Two different positions must sum to zero; `[0, 0]` is true, and one zero alone is insufficient. Exhaust all lists of length 0–4 over -2 through 2, plus generated and larger cases. Duplicates and large signed integers are included. |
| P047 `median` | Nonempty lists of finite integers/floats, including mixed lists and 150 generated all-float lists. Sort conceptually; odd lengths return the middle value, even lengths the true arithmetic mean of the two middle values. Result type is irrelevant under equality; expected floats also receive the absolute tolerance. Cover fractions, negatives, repetitions, and both parities. |
| P053 `add` | Integers up to absolute magnitude `10**29`, plus both bools; no float inputs. Return the exact mathematical sum. Cross large positive/negative values, values around floating precision and 64-bit boundaries, zero, and booleans. `add(True, True) == 2`. |
| P055 `fib` | Every integer 0–86, plus `False` and `True`. Use `F(0)=0`, `F(1)=1`, and exact recurrence values; `F(86)=420196140727489673`. The large case occurs early to reject exponential recursion quickly. Float Binet answers that lose integer precision fail. |
| P064 `vowels_count` | Empty string and otherwise only ASCII letters, both cases. Count a/e/i/o/u anywhere, and count y/Y only if it is the last character. `'' -> 0`, `'Y' -> 1`, `'YYY' -> 1`. No spaces, punctuation, accented letters, or other non-ASCII inputs. |
| P075 `is_multiply_prime` | Exhaust integers -102 through 99. Exactly three prime factors **with multiplicity** are required. Thus 8, 12, 18, 20, 30, 45, 98, and 99 are true; all nonpositive inputs and 1 are false. No values at or above 100. The reference independently forms products of prime triples. |
| P077 `iscube` | Integers of absolute magnitude below `10**26`. Zero and negative integer cubes are true. Use an integer binary-search oracle; test small values, large exact cubes, nearby noncubes, random noncubes, and many negatives. The largest roots are around 464 million. Rounded floating cube-root solutions are permitted and locally verified to pass this range; integer-by-integer searches fail the time limit. No larger magnitudes are used. |
| P095 `check_dict_case` | Empty dictionaries and dictionaries with string keys only; values are irrelevant and varied. Require nonempty input and either every key's `islower()` or every key's `isupper()` to be true. Empty keys, digits-only keys, and uncased symbols force false. Cased letters may coexist with digits, underscores, or symbols. Include Unicode case examples to follow the explicitly chosen Python string rules. The mixed non-string-key statement example is excluded, following the owner. |
| P107 `even_odd_palindrome` | Exhaust every allowed `n` from 1 through 1000. Count palindromic decimal integers in **1 through n inclusive**, separated by numeric even/odd parity, returning the pair `(even_count, odd_count)`. Zero is excluded. An equal tuple/named tuple passes; a list fails ordinary tuple equality. |
| P111 `histogram` | Empty string, or lowercase ASCII single-letter tokens separated by one or more spaces, often with leading/trailing spaces. Ignore empty tokens and return only the letters tied for the highest count. Empty input returns `{}`. Do not test space-only strings, uppercase letters, arbitrary words, or other whitespace separators. |
| P116 `sort_array` | Nonnegative integer lists, including empty input, zero, duplicates, equal-popcount ties, and large powers of two. Sort by `(popcount(abs(value)), signed_value)`. The **only** input containing negatives is `[-2, -3, -4, -5, -6]`, expecting `[-4, -2, -6, -5, -3]`. The conflicting ascending-order examples are replaced by `[1,2,4,3,5]` and `[0,1,2,4,3]`. Returning a sorted copy or mutating then returning the list are both accepted. |
| P121 `solution` | Nonempty integer lists, including negative values. Sum odd-valued elements at zero-based even indices (0, 2, 4, ...). Negative odd numbers count. Include singleton, all-even, repeated, and large integer values. |
| P125 `split_words` | Whitespace has first priority and uses `str.split()` semantics: collapse runs, remove edge empties, and retain commas within tokens. Tests use spaces and newlines, never tabs or carriage returns. With no whitespace, commas cause literal comma splitting; these test inputs always have nonempty pieces. Otherwise count each lowercase ASCII letter with odd zero-based alphabet index (`bdfhjlnprtvxz`), ignoring uppercase, digits, and punctuation. `'' -> 0`; whitespace-only input returns `[]`. No Unicode letter-class ambiguity is introduced. |
| P131 `digits` | Positive integers only; no zero or negatives. Multiply all occurrences of odd decimal digits, ignoring even digits including zero. Return zero if no odd digits exist. Exhaust 1–999 and include embedded zeros, repeated digits, and generated integers up to 70 decimal digits to exercise exact products. |
| P132 `is_nested` | Strings containing only `[` and `]`, including empty input, of length at most 469. True iff **some contiguous substring** is balanced and has maximum nesting depth at least two. The entire string may be unbalanced. `'[][][]'` and `'[[][]['` are false. Exhaust strings of length 0–9 except the exact `'[][]]'` that the owner says is not tested. Include long flat, unclosed, deeply nested, and generated strings, many over 300 characters. The independent quadratic reference scans candidate starting positions. Subsequence enumeration cannot meet the large-case deadline. |
| P160 `do_algebra` | At least two nonnegative integer operands; exactly one fewer operators, each one of `+`, `-`, `*`, `//`, `**`. Use Python arithmetic precedence and associativity: powers right-associate, multiplication/floor division precede addition/subtraction, and other equal-precedence operations left-associate. Include zero operands, `0**0 == 1`, fractional quotients requiring floor division, negative final results, and exponent chains. Exclude expressions that divide by zero and bound exponent sizes to keep evaluation/output practical. Do not test malformed operator/operand lists or negative input operands. |

## Validation

`self_test.py` contains independently written correct submissions for all 20
tasks and deliberately wrong alternatives covering each task's main pitfalls.
It also exercises equality-compatible representations, float tolerance,
unimported annotations, Markdown, missing functions, exceptions, exits,
misleading prints, forged equality, resource exhaustion, and timeouts. It
cross-checks the bracket oracle against exhaustive substring enumeration,
cross-checks the cube oracle on a small exhaustive range, and tests concurrent
verification calls. Run it with `python3 self_test.py`; the captured local run
is in `self_test_results.txt`.

Local validation passed all **96 submission checks**, both independent oracle
cross-checks, and four concurrent verification calls. The full-budget check
returned `FAIL` at 26.00 seconds as intended. Syntax and the owner's explicit
input-domain restrictions were also checked.

The provided local interpreter is **Python 3.10.12**, and NumPy is not installed.
No packages were installed. The implementation uses APIs available in the
required Python 3.12, but a Python 3.12/NumPy execution was not available for
local validation. Actual NumPy interoperability remains untested locally.
