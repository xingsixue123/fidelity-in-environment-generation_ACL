# Hidden grader decisions

## Interface, evidence, and execution

`verifier.py` exposes `verify(task_id, code)`, returning only `"PASS"` or `"FAIL"`.
It is self-contained and needs no task files at grading time. Its only specification
sources were the supplied README, twenty task statements, and sixty graded examples.
No packages were installed and no external task implementations were consulted.

The task statements define the main behavior. Explicit observed expected results
resolve contradictions in docstrings. A demonstrated extra input is included when
needed to reproduce a verdict (notably the empty string for P043). Otherwise the
suite avoids unrelated malformed types and unspecified exception behavior. Where
an accepted example and the wording disagree, tests use their shared interpretation
when possible; the P125 entry explains the deliberate coverage boundary.

Each verification generates a deterministic suite using a task-specific fixed seed.
Suites combine examples, exhaustive small domains, boundary cases, and constructed
and random larger inputs. Expected answers are calculated in the parent by trusted
oracles; submitted text is never compiled or executed there. The entire submission
runs in a fresh `sys.executable` subprocess, with standard library and installed
numpy available. Helpers, imports, classes, and top-level initialization are allowed.
A real module named `__submission__` is registered for normal module/annotation
behavior. Missing imports are not supplied, markdown fences are not stripped, and
syntax errors, loading errors, missing/noncallable functions, call exceptions,
process exits before producing all results, and malformed results fail.

These limits apply to **every task**:

- Four seconds of wall time for loading and each individual call, including result
  normalization. This follows the four-second failing-call examples.
- Twelve seconds of parent-enforced wall time for the complete subprocess, plus
  bounded cleanup. There is also a ten-second CPU soft limit and eleven-second
  hard limit. This prevents a submission from accumulating many slow calls or
  evading a Python alarm. Ordinary correct submissions finish well below these limits.
- One GiB of address space, eight MiB per output file and for the result payload,
  no core dumps, and 64 open descriptors. Numerical libraries use one thread.
  Source text is capped at one MiB. These limits comfortably cover the test data.
- Stdout and stderr go to `/dev/null`: printing neither establishes a verdict nor
  fills a captured-output buffer. JSON results travel through a dedicated file
  descriptor retained by the parent, so replacing its path cannot redirect or
  block the parent read. No pickle or candidate-defined deserialization is used.
- Every run uses a temporary directory next to `verifier.py`, and ordinary process
  descendants in the run's process group are killed on completion or timeout.
  Tests are reconstructed separately before each call, so mutation is allowed and
  cannot contaminate another call. Global state can persist within one submission.
- Exceptions in the grader fail closed. Unknown task IDs and non-string source
  also return `FAIL`. Resource controls provide process isolation, not a complete
  OS security sandbox for deliberately hostile filesystem or process manipulation.

## Comparison policy

Strings compare exactly, including whitespace. Lists and tuples preserve their
specified container type and order; dictionaries compare by keys and values with
no insertion-order requirement. Numeric results use Python numeric equality, so
an exactly equal `int`/`float` or `bool`/`0`/`1` is accepted, consistent with ordinary
Python assertion-based grading. Integer arithmetic is never compared approximately.
P047 alone permits `1e-12` absolute/relative tolerance when a floating result is
involved. NaNs, infinities, generators, sets, and arrays do not substitute for the
specified return types. Ordinary numeric scalar values from numpy are normalized
in the child. Container subclasses are normalized to their base list, tuple, or
dictionary representation.

## Per-task choices

### P015 — `string_sequence` (72 calls)

Inputs are nonnegative integers. Return all decimal integers from zero through
`n`, inclusive, with exactly one ASCII space between them and no edge spaces.
`n=0` returns `"0"`. Negatives have no specified interpretation and are excluded.
Coverage includes every input 0–32, decimal-width transitions, seeded inputs, and
values through 1,000. Comparison is exact string equality; common time limits apply.

### P019 — `sort_numbers` (258 calls)

Inputs contain only the lowercase words `zero` through `nine`, separated by ASCII
spaces; the empty string and repeated/edge spaces are included. Empty tokens are
ignored. Return words in numeric order with duplicates preserved and single spaces.
No arbitrary words, capitalization changes, tabs, or newlines are required.
Coverage includes every ordered pair of number words, repeated words, reverse order,
and random lists. Comparison is exact string equality; common time limits apply.

### P028 — `concatenate` (159 calls)

Inputs are lists of strings, including empty lists and empty strings. All characters
are literal, including Unicode, combining characters, whitespace, and NUL. Return
the ordered concatenation with no added separator or conversion. Large pieces and
random lists supplement the examples. Missing `typing.List` is a loading failure,
as in the supplied example. Comparison is exact string equality; common time limits
apply.

### P035 — `max_element` (272 calls)

Test nonempty lists of finite real numbers, predominantly integers, with some
fractional values. Empty lists and incomparable heterogeneous values are excluded
because no maximum is specified. Return the greatest value; input mutation is
allowed. All-negative lists, singleton/duplicate values, large integers, maximums
in different positions, and the supplied sorted 33-element exponential-recursion
case are included. Comparison is exact numeric equality; common time limits apply.

### P043 — `pairs_sum_to_zero` (931 calls)

Inputs are integer lists, including empty lists. Two distinct **positions** must
sum to zero: `[0, 0]` is true but `[0]` is false. Also test `"" -> False`, because the
reference explicitly rejected a submission on that call despite the list-only
wording. Do not extend this exception to arbitrary strings or iterables. Enumerate
lists of length 1–4 over five small signed values and add larger mixed, same-sign,
and planted-opposite cases. Compare the Boolean by numeric equality; common time
limits apply.

### P047 — `median` (937 calls)

Inputs are nonempty lists of finite real numbers. Sort by value, select the middle
item for odd length, and average the two middle items for even length. The example
`[-10, 4, 6, 1000, 10, 20]` must return **8.0**, as the graded example states; the
statement's 15.0 is erroneous. Empty lists and nonfinite numbers are excluded.
Enumerate short lists, then test negatives, duplicates, odd/even lengths, and exact
binary fractions. Accept numeric results with the small tolerance above. Common
time limits apply.

### P053 — `add` (344 calls)

Inputs are two integers of either sign, consistent with the annotations. Return
exact mathematical addition. Include zero, cancellation, arbitrary-precision
integers up to roughly `10**30`, values around machine/float boundaries, and random
signed pairs. Other input types are not required. Comparison is exact numeric
equality; common time limits apply.

### P055 — `fib` (109 calls)

Use zero-based Fibonacci indexing: `F(0)=0`, `F(1)=1`, and the usual recurrence.
Inputs are nonnegative integers; negative inputs are excluded. Include all 0–100,
the demonstrated expensive `63`, and selected inputs through 300. Results must be
exact integers in value, detecting both naive exponential recursion and inaccurate
floating formulas. An iterative arbitrary-precision oracle supplies results.
Comparison is exact numeric equality; common time limits apply.

### P064 — `vowels_count` (314 calls)

Inputs are words made of ASCII letters, plus the explicitly demonstrated empty
string. Count `a/e/i/o/u` without regard to case; count exactly one extra vowel when
the final character is `y` or `Y`. Earlier `y` characters never contribute. The
empty string returns zero. Enumerate short mixed-case words and add repeated vowels,
consonants, and random words. Punctuation and Unicode case-fold expansion are not
used to decide this word task. Comparison is exact numeric equality; common time
limits apply.

### P075 — `is_multiply_prime` (220 calls)

Inputs are integers less than 100. There is no stated lower bound, and `-98` is an
explicit reference case, so negative integers, zero, and one are tested and false.
True means a product of exactly three positive primes, **counting multiplicity**:
8, 12, and 27 qualify; 16 and 64 do not. Exhaustively test -110 through 99, plus
larger-magnitude negatives. The oracle enumerates prime triples independently of
candidate factorization strategies. Compare the Boolean by numeric equality;
common time limits apply. No inputs at or above 100 are used.

### P077 — `iscube` (2,329 calls)

All integers of either sign are allowed, with zero and negative cubes included.
Use exact integer binary search, never a floating cube root as the oracle. Test a
small exhaustive interval, cubes and near-cubes for many signed roots, the two
provided timeout inputs, and large exact cases through roots of `2**53+1`.
Near-cubes differ by one or two, preventing a floating tolerance from classifying
them as cubes. Large values require a practical root search rather than linear
enumeration. Compare the Boolean by numeric equality; common time limits apply.

### P095 — `check_dict_case` (759 calls)

Input is a dictionary; values do not affect the answer. It must be nonempty and
all keys must be strings satisfying `str.islower()`, or all must satisfy
`str.isupper()`. A key containing no cased character is neither: `""`, digits-only,
and punctuation-only keys make the result false. A cased key can contain digits
or punctuation. Use Python's Unicode case semantics, matching the accepted
submission. Mixed case across keys, mixed case within a key, non-string keys,
Unicode letters, and a large cross-product of key pairs are covered. Compare the
Boolean by numeric equality; common time limits apply.

### P107 — `even_odd_palindrome` (1,000 calls)

Exhaust the entire stated domain `1 <= n <= 1000`. Count decimal palindromic
**values** from 1 through `n`, inclusive, separated by integer parity, not by digit
count. Zero is excluded. Return a tuple `(even_count, odd_count)`. A prefix-count
oracle builds answers independently of each candidate call. Tuple shape and numeric
equality of both elements are required; common time limits apply.

### P111 — `histogram` (524 calls)

Inputs are ASCII lowercase letters separated by ASCII spaces, including empty
and all-space strings and repeated/edge spaces. Return only the maximally frequent
letters and their counts, preserving all ties; no tokens means `{}`. Enumerate
short strings over three letters and add larger alphabets, random counts, and
spacing cases. Dictionary order is immaterial, but extra keys are wrong. Compare
keys exactly and counts numerically; common time limits apply.

### P116 — `sort_array` (549 calls)

Negative integers are valid because both the statement examples and reference tests
use them. Sort by `(number_of_ones_in_abs_value, signed_decimal_value)`, ascending.
This matches `bin(x).count('1')`; neither a sign bit nor a fixed-width two's complement
representation is counted. The actual demonstrated results override erroneous
example lists: `[1,5,2,3,4] -> [1,2,4,3,5]` and
`[-2,-3,-4,-5,-6] -> [-4,-2,-6,-5,-3]`. Empty lists, zero, duplicates, tie breaks,
powers of two and neighbors, and wide integers are included. Return a list with
exact ordered numeric values; common time limits apply.

### P121 — `solution` (948 calls)

Inputs are nonempty integer lists. Positions are zero-based: inspect indices
0, 2, 4, and so on, and sum only odd values there. Negative odd values contribute
their negative values. Empty lists are excluded to respect the explicit domain.
Enumerate short signed lists and add singleton, parity, large-integer, and random
cases. Comparison is exact numeric equality; common time limits apply.

### P125 — `split_words` (616 calls)

Whitespace splitting takes priority over commas and uses `str.split()` to discard
empty whitespace fields. If there are commas and no qualifying whitespace, use
`str.split(',')` and **preserve empty comma fields**. With neither delimiter, count
ASCII lowercase letters in `bdfhjlnprtvxz`; other ASCII characters do not count.
The empty string therefore returns integer zero.

The accepted submission checks specifically for a literal space, even though the
wording says whitespace. To avoid rejecting either that accepted behavior or a
literal reading of the statement, separator tests contain an ASCII space whenever
whitespace is present. Mixed tabs/newlines **with** an ordinary space are tested;
tab-only/newline-only separators are deliberately untested. Undelimited Unicode
letters are also excluded because the alphabet is given as a–z while the accepted
code uses Unicode `islower()`. These are compatibility coverage boundaries, not
claims that the broader interpretations are wrong. Compare returned lists exactly
or the returned count numerically; common time limits apply.

### P131 — `digits` (2,210 calls)

Inputs are positive integers, as stated. Multiply all occurrences of odd decimal
digits, ignoring even digits (including zero); return zero if none are odd.
Neither a sum nor a product of distinct digits is sufficient. Zero and negatives
are outside the required domain. Exhaust 1–2000 and add repeated digits, zero-heavy
numbers, and random integers of up to 81 digits. Comparison is exact numeric
equality; common time limits apply.

### P132 — `is_nested` (8,389 calls)

Inputs contain only `[` and `]`, including the empty string and malformed bracket
strings. Return true when there exists a **contiguous balanced bracket segment**
with nesting depth at least two. Unmatched brackets outside that segment are
allowed, as `[[]][[` demonstrates. Arbitrarily deleting intervening brackets is
not allowed: the reference rejects `[][][]` even though it contains `[[]]` as a
noncontiguous subsequence. Likewise, mere balance or two separate pairs is not
sufficient. `[[][]]` is true, so looking only for the literal substring `[[]]` is
also insufficient.

The oracle tracks matched pairs and detects when a matched outer pair encloses a
matched inner pair. All bracket strings through length 12 are covered, together
with longer balanced, unbalanced, flat, and random strings. An independent bounded
substring checker validates this interpretation during local testing. Compare the
Boolean by numeric equality; common time limits apply.

### P160 — `do_algebra` (4,382 calls)

Inputs contain at least one operator, with one more operand than operators.
Operands are nonnegative integers; operators are exactly `+`, `-`, `*`, `//`, `**`.
Use Python arithmetic precedence: exponentiation first and right-associative,
then multiplication/floor division left-associatively, then addition/subtraction
left-associatively. This includes `0**0 == 1`. The final result may be negative.
Expressions that divide by zero are excluded because no exception contract is
specified. Generated powers and intermediate integer sizes are bounded to keep
the suite practical (nontrivial exponents at most 512, intermediates at most 4096
bits), without replacing exact integer arithmetic with floating point.

An independent shunting-yard evaluator supplies expectations. Tests exhaust all
single operators over operands 0–12 and all two-operator patterns over operands
0–4, subject to the definedness/size bounds, plus longer expressions and large
integer operands. Precedence, associativity, zeros, floor rounding, and all five
operators receive coverage. Comparison is exact numeric equality; common time
limits apply.

## Validation and limitations

The final run passed **118 of 118 subprocess checks**, reproducing **60 of 60**
supplied verdicts. It completed in 24.70 seconds when running four verifications
concurrently; the slowest individual verification was the intentional 12-second
wall-timeout test. Across all twenty task suites there are 25,322 function calls.

`validate_grader.py` contains independent correct implementations for all twenty
tasks, twenty deliberately wrong variants, checks of the mathematical oracles,
and subprocess lifecycle tests. It optionally reads the supplied examples:

```sh
python3 validate_grader.py --examples /path/to/spec_k3_2/examples
```

Validation checks all sixty supplied verdicts, missing imports/functions, syntax
and runtime errors, import/call/printing loops, disabled alarms, CPU and wall
limits, memory exhaustion, early exits, ignored printing, allowed input mutation,
container types, and replacement of the result path by a FIFO. The final validation
results are recorded in `validation.log`. The local interpreter is Python 3.10.12;
the implementation uses standard-library APIs also available on the specified
Python 3.12 environment. No Python 3.12-specific feature is required.

These are finite hidden suites, not a proof of correctness for all unbounded
inputs. The explicit small domains are exhausted where practical; deterministic
boundary and randomized cases cover the remaining domains. No expected answer or
reference implementation is sent to the candidate subprocess.
