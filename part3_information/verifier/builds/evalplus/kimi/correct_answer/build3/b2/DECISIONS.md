# Verification decisions

## General policy

`verifier.py` validates the task id, builds deterministic tests, and executes each
submission with `sys.executable -I` in a new process group. Submission output is
redirected to `/dev/null`; it cannot corrupt the verdict channel. Each function
call has a 2-second alarm and the whole submission has a 25-second wall-clock
timeout. Syntax errors, import errors, missing functions, exceptions, non-finite
results, and timeouts return `FAIL`. All verifier exceptions are contained and
also return `FAIL`.

Arguments and results use a typed serialization. Thus booleans are not confused
with integers, tuples are not confused with lists, and non-string dictionary
keys survive transport. Numeric results use exact equality without tolerance;
integral floats and integers compare equal, while booleans remain distinct.
Dictionary order is ignored. Tests use fixed random seeds, so the
verdicts are reproducible. No test uses malformed arguments outside a task's
stated domain merely to require particular exception behavior.

## Per-task tests and domains

- **P015**: nonnegative integers, including every value from 0 through 64 and
  larger values 100 and 255. The exact inclusive, single-space-delimited string
  is required.
- **P019**: strings containing the ten stated English numerals. Tests include
  the empty string, repeated whitespace, all singletons, all ordered pairs, and
  seeded lists with duplicates. Sorting is numeric rather than lexicographic.
- **P028**: lists of strings, including empty lists/strings, Unicode, and seeded
  lists. The result is concatenation without a separator.
- **P035**: nonempty lists of mutually comparable values. Tests cover negative
  and repeated numbers, integers, floats, strings, and seeded integer lists.
- **P043**: integer lists. All lists of length 0 through 4 over `[-2,-1,0,1,2]`
  are tested, plus large values and zero duplicates. "Distinct elements" means
  distinct positions, so `[0,0]` is true and `[0]` is false.
- **P047**: nonempty numeric lists. Odd lengths return the middle value; even
  lengths return the arithmetic mean of the two middle values. Empty-list
  behavior is unspecified and is not tested.
- **P053**: integers, including all pairs from -8 through 8 and large positive
  and negative values. Exact integer addition is required.
- **P055**: `fib(0)=0`, `fib(1)=1`, with the usual recurrence thereafter.
  Inputs 0 through 50, 75, and 100 are tested. Negative inputs are outside the
  task's implicit domain.
- **P064**: strings, case-insensitively counting `a,e,i,o,u`, plus `y` only as
  the final character. Empty strings, repeated/final/interior `y`, uppercase,
  and seeded words are included.
- **P075**: every integer from -100 through 99. The three prime factors are
  counted with multiplicity, so 8, 12, and 30 are true; values below 2 are
  false. Although the statement only promises inputs below 100, negative input
  handling follows naturally from the definition.
- **P077**: integers. Tests include every value from -300 through 300, exact
  positive and negative cubes and their neighbors, and cubes through
  `10000**3`. The oracle uses exact integer arithmetic, not floating cube roots.
- **P095**: dictionaries with arbitrary keys. The dictionary must be nonempty
  and every key must be a string; then either every key must satisfy
  `str.islower()` or every key must satisfy `str.isupper()`. Numeric-only and
  punctuation-only strings therefore return false, matching the usual meaning
  of lower/upper case and the reference implementation. Unicode cased keys and
  non-string keys are included.
- **P107**: every allowed input `1 <= n <= 1000`. The range is inclusive of
  `n`; the exact `(even_count, odd_count)` tuple is required.
- **P111**: space-separated lowercase letters, including empty/whitespace-only
  input, repeated whitespace, ties, and seeded inputs. The result contains all
  and only letters attaining the maximum count; dictionary order is irrelevant.
- **P116**: the prose rule is ascending `(number_of_1_bits, decimal_value)`,
  using `bin(value).count("1")` for the signed example. Empty, duplicate, and
  seeded nonnegative arrays are tested. The statement is internally
  inconsistent: its first example should be `[1,2,4,3,5]` under this rule, and
  its third should be `[0,1,2,4,3]`; its negative example also differs. For
  those three literal example inputs only, both the displayed output and the
  prose-rule output are accepted. All other tests enforce the prose rule. This
  deliberate compatibility exception also allows the supplied reference.
- **P121**: lists of integers, including empty lists, negative odd values, and
  seeded lists. Positions are zero-based: sum odd values at indices 0, 2, 4,
  and so on. Empty input is included as the natural additive boundary despite
  the statement saying nonempty.
- **P125**: whitespace splitting takes priority over comma splitting. With no
  whitespace or comma, count only ASCII lowercase letters whose zero-based
  alphabet index is odd. Tests include empty strings, mixed whitespace,
  consecutive commas, punctuation, and seeded strings.
- **P131**: every integer from 0 through 1000 plus larger values. Zero is a
  harmless boundary extension of the positive-input domain. Even digits,
  including zero, do not multiply the result; if no odd digit exists, return 0.
- **P132**: the literal definition is used: a nested valid bracket subsequence
  exists exactly when `[[]]` occurs as a (not necessarily contiguous)
  subsequence. Tests include the examples, malformed prefixes/suffixes, and
  exhaustive short strings that have too few opening or closing brackets.
  The supplied reference instead recognizes nested balanced contiguous spans
  and returns false for noncontiguous cases such as `[][][]`. Because
  "subsequence" and the examples/reference admit these two interpretations,
  either result is accepted for inputs where they differ. Inputs where they
  agree still have one mandatory result.
- **P160**: valid operator/operand lists with ordinary Python precedence and
  associativity. Tests cover all five operators, subtraction and floor-division
  ordering, right-associative exponentiation, mixed expressions, and seeded
  nonzero-divisor expressions. Results are exact integers. Division by zero and
  malformed lists/operators are outside the domain and are not tested.

## Validation

All supplied references were run during development and pass. Twenty
deliberately wrong implementations (one per task) were checked and rejected.
Additional checks covered invalid task ids, non-string source, syntax errors,
missing functions, exceptions, `sys.exit`, NaN results, debug printing, and
function-level/top-level infinite loops.
