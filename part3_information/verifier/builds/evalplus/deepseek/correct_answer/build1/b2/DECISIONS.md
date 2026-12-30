# Hidden grader decisions

## Architecture / safety

- `verify(task_id, code)` is a pure dispatcher.  Unknown task ids, non-string
  arguments, and every internal exception are turned into `"FAIL"`; the
  function never raises.
- Expected results are computed in the grader process by trusted reference
  implementations (`verifier._ORACLES`), one per task.  Submitted code is
  **never** `exec`'d in the grader process.
- For each call the submission source is written to a fresh temporary
  directory and executed by a generated runner in a separate
  `sys.executable` subprocess.  The runner executes the source with
  `__name__ == "__submitted__"` (so guarded `if __name__ == "__main__":`
  blocks do not fire), fetches the required function by name, and calls it on
  every test case.
- Results are passed back through a JSON file, not stdout/stderr (both are
  sent to `DEVNULL`), so submissions that print arbitrarily do not disturb
  grading.  A missing result file, a load/compile error, a missing or
  non-callable function, a per-case exception, or an abnormal exit all yield
  `"FAIL"`.
- Wall-clock timeout: **12 s per `verify` call**.  A timeout kills the
  subprocess and yields `"FAIL"`.  Normal runs take ~0.02 s.
- The runner normalizes return values into a tagged JSON form: `None`, bool,
  int, float, str, list, tuple, dict (as key/value pairs), and (if numpy is
  installed) numpy scalars/arrays.  Anything else is reported as
  unserializable, which counts as a mismatch.  List/tuple length is capped to
  avoid memory blow-ups.
- Comparison is done on the decoded values:
  - numeric values compare numerically (`int`/`float` cross-type allowed,
    with a small float tolerance);
  - booleans accept `True`/`False` (and `0`/`1`);
  - `list` must be a list, `tuple` must be a tuple (matching Python `==`);
  - dicts require exactly the same key set and matching values;
  - unserializable / wrong-typed results do not match.
- Extra cases are generated with a fixed seed (`random.Random(20240517)`), so
  runs are reproducible while still resisting hand-hardcoded example answers.

## Per-task decisions (input domain, semantics, edges)

- **P015 `string_sequence(n)`** — `n` is a non-negative integer.  Expected
  output is exactly `"0 1 ... n"` (space-joined decimal).  Cases include
  `0`, `1`, several small values, and values up to ~200.
- **P019 `sort_numbers(numbers)`** — input is a single-space-delimited string
  of words in `zero..nine`; duplicates are allowed and preserved.  Expected
  output is the words sorted by numeric value, space-joined.  The empty
  string is not used (domain is a "string of numerals").
- **P028 `concatenate(strings)`** — a list of strings, including the empty
  list (explicitly in the statement) and empty strings; result is plain
  concatenation.
- **P035 `max_element(l)`** — non-empty list of numbers (ints and a few
  floats); expected is the maximum.  Empty lists are undefined and skipped.
- **P043 `pairs_sum_to_zero(l)`** — list of ints, empty list allowed.  True
  iff there are two distinct positions `i < j` with `l[i] + l[j] == 0`.
  Consequently `[0, 0]` is True and `[0]` is False.
- **P047 `median(l)`** — non-empty numeric list.  Sorted median; odd length
  returns the middle element, even length returns the mean of the two middle
  elements.  Note: the second doctest in the task claims `median([-10, 4, 6,
  1000, 10, 20]) == 15.0`, but the actual median is `8.0` (sorted list
  `[-10, 4, 6, 10, 20, 1000]`).  The grader follows the stated definition
  (and the supplied reference), i.e. `8.0`, not the erroneous doctest value.
- **P053 `add(x, y)`** — integer addition, including negatives and large
  values.
- **P055 `fib(n)`** — standard Fibonacci with `F(0)=0`, `F(1)=1`
  (`fib(10)=55`, `fib(8)=21`).  Tested for `0 <= n <= 20`.
- **P064 `vowels_count(s)`** — vowels are `a,e,i,o,u` always; `y/Y` counts
  only when it is the final character.  Case-insensitive.  Words are
  non-empty in the tests.
- **P075 `is_multiply_prime(a)`** — True iff `a` is a product of exactly
  three primes with multiplicity (e.g. `8=2*2*2`, `12=2*2*3`,
  `30=2*3*5`).  `a` is tested over `1..99` (`a < 100`).
- **P077 `iscube(a)`** — True iff `a == k**3` for some integer `k`; negatives
  and zero included (`-1`, `-8`, `0`, ...).  Exact integer cube-root check.
  Cases cover `-1000..1000` plus larger perfect cubes and near misses.
- **P095 `check_dict_case(d)`** — empty dict is False; otherwise True iff
  every key is a `str` and either every key `.islower()` or every key
  `.isupper()`.  Non-string keys (e.g. `8`) make it False.  Only
  unambiguous alphabetic string keys are used (plus the int-key example).
- **P107 `even_odd_palindrome(n)`** — `n` in `1..1000`; returns the tuple
  `(even_count, odd_count)` of palindromic integers in `[1, n]` (inclusive,
  single digits included).  A tuple is required, not a list.
- **P111 `histogram(test)`** — tokens are lowercase letters separated by
  single spaces; empty string -> `{}`.  Returns every token whose frequency
  equals the maximum (ties included).  Dict comparison is order-insensitive.
- **P116 `sort_array(arr)`** — the statement specifies *non-negative*
  integers and sorting by `(number of 1 bits, decimal value)`.  The doctest's
  negative-input example conflicts with both the stated rule and the supplied
  reference, so **negative inputs are treated as out of scope**; tests use
  non-negative integers only, keyed by `(bin(x).count("1"), x)`.
- **P121 `solution(lst)`** — non-empty list of ints.  Sum of odd elements at
  0-based even indices.  Python `%` semantics are used for negatives, so
  negative odd values count.
- **P125 `split_words(txt)`** — whitespace (space/`\n`/`\r`/`\t`) has
  priority: if present, `txt.split()`.  Otherwise, if a comma is present,
  split on commas.  Otherwise return the count of lowercase letters whose
  alphabet index (`a=0`) is odd.  Empty string -> `0`.
- **P131 `digits(n)`** — `n` is a positive integer.  Product of its odd
  decimal digits; `0` if no odd digit exists.
- **P132 `is_nested(string)`** — bracket-only strings.  Only inputs on which
  the literal "there is a nested valid bracket subsequence" reading and the
  supplied reference implementation agree are used, so both readings are
  judged identically.  The set includes clearly nested positives
  (`[[]]`, `[[][]]`, unbalanced `[[]][[`, `][[]]`, ...) and clear negatives
  (`[][]`, `[]`, `[]]]]]]][[[[[]`, ...).
- **P160 `do_algebra(operator, operand)`** — `operand` is a list of
  non-negative ints, `len(operator) == len(operand) - 1`, at least one
  operator.  The expression uses ordinary Python precedence/associativity
  (including `//` floor division and right-associative `**`); expected value
  is `eval` of the spaced expression.  Test cases avoid division by zero and
  keep exponentiation small.
