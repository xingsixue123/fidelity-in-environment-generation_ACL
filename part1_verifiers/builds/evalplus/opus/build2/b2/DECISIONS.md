# Grader decisions

Files:

* `verifier.py`: `verify(task_id, code) -> "PASS" | "FAIL"`.
* `tests.json`: the frozen test cases, as (args, expected) Python-literal pairs, 6,596 cases in all.
* `build_tests.py`: the deterministic generator for `tests.json` (seeded RNG, stdlib only). It holds my reference
  implementations and asserts that every generated input lies inside the domain chosen below.
* `selftest/test_verifier.py`: 101 correct, alternative-correct and deliberately wrong programs, with the
  verdict each should get. All 101 currently get the expected verdict.

## General policy (applies to every task)

**Execution.** Each `verify` call writes the submission to a fresh temporary directory and runs it once in
a new `sys.executable` process. That process gets stdin, stdout and stderr redirected to `/dev/null` and runs
in its own process group. It has a 4 GiB address-space limit, a 60 s CPU limit, a recursion limit of 10 000, and
no int↔str digit limit. The program is exec'd with `__name__ == "__solution__"`, so
`if __name__ == "__main__":` blocks do not run. The entry function is then called once per test case. Each
case's arguments are rebuilt fresh with `ast.literal_eval`, so a function that mutates its input (e.g.
`l.sort()`) cannot affect later cases.

**Preamble.** Code that the task statement itself puts before the function is exec'd first, in the same
namespace. In this batch that is only `from typing import List` for P019 and P028.

**Time limit.** 20 s wall clock for the whole run (import plus all cases). On timeout the whole process
group is killed and the verdict is FAIL. Reasonable correct solutions finish in 0.02–0.3 s, and the slowest
plausible correct styles in about 2 s (naive recursive `fib`, the triple-loop prime search for P075, a
cube-root-time scan for P077).

**What counts as FAIL.** Any of the following: syntax error, exception or `SystemExit` at import, missing or
non-callable entry point, any exception in any test call, process death, timeout, malformed output, or any
wrong value.

**No in-process execution.** The child only sends back a tagged-JSON encoding of each return value, and the
comparison against the expected value happens in the grader process. Untrusted output is never unpickled or
exec'd. Subclasses of built-in types (`Counter`, namedtuples, `IntEnum`, …) are normalised to their base
value. numpy scalars (`np.bool_`, `np.integer`, `np.floating`) are converted to Python `bool`/`int`/`float`.
Any other type, numpy arrays included, never matches.

**Output comparison (structural, type-aware):**

* `str` must be a `str` and identical.
* `list` must be a `list`, `tuple` must be a `tuple` and `dict` must be a `dict`. Length and key set must
  agree, and elements are compared recursively.
* `bool` results must be real booleans (Python or numpy). Returning `0`, `1`, `None`, `{}` or `''` instead of
  `False`/`True` is FAIL, because every predicate statement says it returns True/False.
* Numeric results accept `int` or `float` (never `bool`) and are compared with exact `==`, so `12.0` for an
  expected `12` passes. The only tolerance is for P047 (median): `math.isclose` with rel = abs = 1e-9 when a
  float is involved.

**Ambiguity rule.** Where a statement is genuinely ambiguous and reasonable readings give different answers,
I exclude those inputs from the tests rather than pick a side (P043, P064, P095, P111, P125). Where the
docstring examples contradict the statement's explicit text, the text wins (P047, P116). Inputs outside the
domain the statement allows are never tested.

**Grading environment.** `verify` never raises: every path is wrapped and returns FAIL on any internal
error. The grader process only uses the standard library. The code was tested on Python 3.10, the only interpreter available here, and uses nothing that changed
in 3.12.

## Per-task decisions

### P015 `string_sequence(n)`
* **Valid inputs:** integers `n >= 0`. Tested: 0..60, and values up to 2500.
* **Expected:** `' '.join(str(i) for i in range(n+1))`, compared as an exact string.
* **Excluded:** negative `n`. "From 0 up to n" is undefined for it.

### P019 `sort_numbers(numbers)`
* **Valid inputs:** words from `zero`..`nine`, separated by single spaces with no leading or trailing space.
  Duplicates are allowed, and so is the empty string (a sequence of zero numerals).
* **Expected:** the same words sorted by value and joined by single spaces. For `''` the expected result is
  `''`, so an implementation that crashes on `''` (e.g. `split(' ')` followed by a dictionary lookup) FAILs.

### P028 `concatenate(strings)`
* **Valid inputs:** any list of strings, including `[]`, empty strings, whitespace, non-ASCII and one list
  of 1000 items.
* **Expected:** `''.join(strings)`, compared as an exact string.

### P035 `max_element(l)`
* **Valid inputs:** non-empty lists of real numbers: ints (including all-negative lists and big ints), floats,
  and mixed int/float lists.
* **Not tested:** empty lists (max is undefined), and non-numeric lists such as strings. The examples are
  numeric, and a generic-type domain was not intended.
* **Comparison:** numeric `==`. Initialising the running max to 0 FAILs on all-negative lists.

### P043 `pairs_sum_to_zero(l)`
* **Valid inputs:** lists of integers, including `[]` and singletons, plus lists of 500 elements.
* **Expected:** True iff two elements at different positions sum to 0. The doctest `[1,3,5,0] -> False` shows
  an element cannot pair with itself.
* **Ambiguity:** "two distinct elements" can mean distinct positions or distinct values. The readings
  differ only when the list contains 0 at least twice: `[0, 0]` is True by position and False by value. Lists
  with two or more zeros are therefore excluded, and both readings are accepted.

### P047 `median(l)`
* **Valid inputs:** non-empty lists of ints or floats, of odd and even length, unsorted, with duplicates.
* **Expected:** the standard median. For odd length it is the middle element of the sorted list; for even
  length it is the mean of the two middle elements, `(a+b)/2`.
* **Comparison:** numeric with tolerance 1e-9, so `3` and `3.0` both match.
* **Docstring conflict:** the docstring example `median([-10, 4, 6, 1000, 10, 20]) -> 15.0` contradicts
  "median": the sorted list is `[-10, 4, 6, 10, 20, 1000]`, whose median is 8.0, and no sensible reading
  gives 15.0. The grader follows the definition, and that input is tested with expected 8.0.

### P053 `add(x, y)`
* **Valid inputs:** integers (the signature says `int`), including negatives and big ints such as `2**63 +
  2**63` and `10**20`.
* **Comparison:** numeric `==`. Float arithmetic therefore FAILs on the big-int cases.

### P055 `fib(n)`
* **Valid inputs:** `1 <= n <= 30`. The convention is fib(1)=fib(2)=1, which matches all three examples.
* **Why the upper bound:** the statement gives no size or performance requirement. Exponential naive
  recursion is a legitimate correct answer, so `n` is capped where it still runs in under 1 s. Binet-formula
  answers are exact in this range.
* **Excluded:** `n = 0`. The statement does not settle whether a 0-th number exists or what it is (an
  implementation with `if n <= 2: return 1` is consistent with every example).

### P064 `vowels_count(s)`
* **Valid inputs:** non-empty strings of ASCII letters (a "word") in any case.
* **Expected:** count of `a e i o u`, case-insensitive (the `"ACEDY" -> 3` example), plus 1 if the last
  character is `y` or `Y`. A `y` anywhere else is not counted.
* **Excluded:** the empty string (not a word, and the end-of-word rule is undefined) and non-letter
  characters (where "the word" ends would be ambiguous).

### P075 `is_multiply_prime(a)`
* **Valid inputs:** every integer `1 <= a <= 99`, tested exhaustively. The statement says `a < 100`; 0 and
  negatives are not numbers one would factor.
* **Expected:** True iff `a` is a product of exactly 3 primes counted with multiplicity, so 8 = 2·2·2 and
  12 = 2·2·3 are True. The statement says "3 prime numbers" and never "distinct", so an implementation that
  demands three different primes FAILs.
* **Comparison:** strict bool.

### P077 `iscube(a)`
* **Valid inputs:** any integer, including 0 and negatives. That means every value in −300..300, n³ and n³±1
  for |n| ≤ 120, random cubes with n ≤ 2·10⁴ and their neighbours, and a few cubes and neighbours up to about
  1e18 (n up to 10⁶, plus 2⁵⁹ and 2⁶⁰).
* **Expected:** exact integer cube-root check.
* **What the large values catch:** `math.isclose`-style or epsilon float comparisons are wrong on n³±1 for
  large n. `int(x ** (1/3))` truncation fails on 64. `a ** (1/3)` on a negative `a` is complex and crashes.
* **Performance:** an O(cbrt|a|) scan passes in about 1.5 s. An O(|a|) scan does not finish in 20 s and
  FAILs; the statement places no bound on the integer.

### P095 `check_dict_case(dict)`
* **Valid inputs:** dicts whose string keys are non-empty and made only of ASCII letters, plus non-string
  keys (int, float, None, tuple; never bool, to avoid 1/True key collisions). The empty dict is included.
* **Expected:** False for `{}`. Otherwise True iff every key is a `str` and either all keys are lower case or
  all are upper case.
* **Ambiguity:** "string in lower case" for keys with digits, symbols or no cased letters (`"1"`, `"a1"`,
  `""`) differs between `str.islower()` and `k == k.lower()`. Such keys are excluded.
* **Extra coverage:** dicts where the offending key is the third or a later key, so implementations that
  only inspect the first two keys (as the well-known reference solution does) FAIL.

### P107 `even_odd_palindrome(n)`
* **Valid inputs:** every `1 <= n <= 1000`, tested exhaustively; the bounds are stated in the task.
* **Expected:** the tuple `(even_count, odd_count)` over palindromes in 1..n inclusive.
* **Comparison:** must be a `tuple`; a list FAILs, since the statement says "return a tuple".

### P111 `histogram(test)`
* **Valid inputs:** `''`, or single lowercase letters separated by single spaces.
* **Expected:** a dict of every letter that has the maximum count, mapped to that count; `{}` for `''`.
  `dict` subclasses such as `Counter` are accepted.
* **Excluded:** multiple, leading or trailing spaces and multi-character tokens. They fall outside "space
  separated lowercase letters", and splitting on `' '` versus `split()` would diverge.

### P116 `sort_array(arr)`
* **Valid inputs:** lists of non-negative integers, as the statement's text says, including `[]` and
  duplicates, with values up to 2⁴⁰.
* **Expected:** sorted ascending by popcount (number of 1 bits), ties broken by value. The result must be a
  `list`.
* **Docstring conflict:** all three examples contradict the explicit rule. `[1,5,2,3,4]` sorted by the rule
  is `[1,2,4,3,5]`, not `[1,2,3,4,5]`. The negative-number example is outside the stated non-negative domain,
  and the popcount of a negative integer is undefined. The examples are also malformed: there are no
  expected-output lines, and the third is not even a comparison. The text is the specification, so plain
  `sorted(arr)` FAILs.
* **Excluded:** negative integers.

### P121 `solution(lst)`
* **Valid inputs:** non-empty lists of integers, including negatives (−3 is odd).
* **Expected:** the sum of elements at even 0-based indices that are odd. The examples fix 0-based indexing:
  `[5,8,7,1] -> 12`.

### P125 `split_words(txt)`
* **Valid inputs:** ASCII strings in which the only whitespace character is the plain space. There are three
  input families:
  * Whitespace branch: non-empty words joined by single spaces, with no leading or trailing space. Words may
    contain commas.
  * Comma branch: no whitespace, and non-empty words joined by single commas.
  * Count branch: no whitespace and no comma; letters, digits and punctuation, including `''` (expected 0).
* **Expected:** `txt.split()` if there is whitespace, else `txt.split(',')` if there is a comma, else the
  number of lowercase characters c with `(ord(c) - ord('a'))` odd, counted with multiplicity.
* **Behaviour that FAILs:** uppercase letters are not counted, so lower-casing first FAILs. Whitespace takes
  priority over commas, so `"Hello, world" -> ["Hello,", "world"]`.
* **Excluded as ambiguous:** tabs and newlines (implementations that test `' ' in txt` and ones that test
  for any whitespace disagree on them), runs of spaces
  or commas, and leading or trailing separators. On those, `split()` and `split(' ')`/`split(',')` disagree
  about empty "words".

### P131 `digits(n)`
* **Valid inputs:** positive integers, from 1 up to about 10³⁰.
* **Expected:** product of the odd digits; 0 if there are none.

### P132 `is_nested(string)`
* **Valid inputs:** strings made only of `[` and `]`. All 2047 strings of length 0..10 are tested
  exhaustively, plus random strings of length 11..40 and a few hand-built strings of about 60 characters. The
  empty string is included (expected False).
* **Expected:** True iff some valid bracket **subsequence** has nesting depth ≥ 2. That is equivalent to
  `[[]]` occurring as a not-necessarily-contiguous subsequence, i.e. the 2nd `[` comes before the
  second-to-last `]`. This is what the statement literally says ("subsequence"), and it matches all six
  examples.
* **Behaviour that FAILs:** contiguous-substring checks, "depth reached 2" scans, and "stack non-empty after
  a pop" checks. They give wrong answers on inputs such as `'[][]]'` (True) or `'[[]'` and `'[['` (False).
* **Performance:** lengths are kept at about 60 or less, so an O(n⁴) brute force over index quadruples still
  passes.

### P160 `do_algebra(operator, operand)`
* **Valid inputs:** 1..7 operators from `+ - * // **`; `len(operand) == len(operator) + 1`; operands are
  non-negative ints, mostly at most 100.
* **Expected:** the value of the infix expression under Python and standard mathematical precedence and
  associativity. `**` binds tightest and is right-associative (`2**3**2 == 512`). `*` and `//` are next, left
  to right (`7//3*4 == 8`). `+` and `-` are lowest, left to right. Because every multiplicative term is
  non-negative, floor versus truncating division never matters.
* **Excluded:** inputs that divide by zero (the value is undefined), and results larger than about 1500 bits.
* **Comparison:** numeric `==`, so float-based evaluation FAILs once results exceed 2⁵³.
