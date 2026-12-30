# Grader decisions

## Mechanism (all tasks)

* `verify(task_id, code)` writes the submission, a pickled list of argument lists (inputs only) and a small harness
  into a fresh temp dir and runs `sys.executable harness` in a new session (process group) with
  stdin/stdout/stderr discarded, a 10 s wall-clock limit, `RLIMIT_AS` 3 GB, `RLIMIT_FSIZE` 16 MB, 1 BLAS thread.
  On timeout the whole process group is SIGKILLed.  Typical wall time per call: 0.03-0.5 s.
* The submission is exec'd with `__name__ == "submission"` (so `if __name__ == "__main__":` blocks do not run);
  top-level prints are swallowed.  The task function is looked up by name; missing / not callable / syntax error /
  exception at import / `sys.exit` at import -> FAIL.
* One subprocess per verify call evaluates all cases; every call gets a deep copy of its arguments (mutation of an
  argument cannot leak into later cases, and is not itself penalised).  First exception in any case -> FAIL.
* Expected outputs are computed in the grader process by independent reference implementations
  (`r_*` in `verifier.py`); the child never sees them.  Results return as tagged JSON (no pickle from the child)
  and are decoded and compared in the grader.  numpy scalars/arrays are converted to plain Python before comparing.
* Comparison is **type-strict** unless noted: `bool` is not `int`, `int` is not `float`, `list` is not `tuple`,
  dict compared as a mapping (order-free).  Only P047 compares numerically (int/float interchangeable, 1e-9 rel.).
* All test data is generated from fixed seeds (no dependence on hash randomisation): deterministic grading.
* Time limits are generous on purpose (10 s for ~100-5000 tiny calls): naive-but-correct solutions
  (exponential recursion for `fib` up to n=30, O(n^2)/O(n^3) pair search, O(|a|) cube search, recursion for
  `concatenate`/`string_sequence`) are accepted; input sizes were chosen so that default recursion depth (1000) and
  O(n^2) algorithms are not penalised.

## Per task

**P015 string_sequence** - n in {0..30, 50, 99, 100, 101, 200, 257, 300} (n >= 0).  Exact string, single spaces,
no trailing space.  n capped at 300 so a recursive implementation is not killed by the recursion limit.

**P019 sort_numbers** - single-space separated words from zero..nine (duplicates allowed) and the empty string
(-> `''`).  Output exact string.  Ascending numeric order.

**P028 concatenate** - lists of 0..150 strings (empty list -> `''`, empty strings, spaces, newline, non-ASCII).
Exact string.

**P035 max_element** - non-empty lists of ints (negative, huge, all-negative, duplicates, length up to 1000) and
some lists of floats.  The returned object must be the maximum with its own type (an int list must yield an int).

**P043 pairs_sum_to_zero** - lists of ints incl. `[]`.  "Two distinct elements" is read as two different positions
(so `[0, 0]` -> True, `[0]` / `[1, 3, 5, 0]` -> False, `[3, 3, -3]` -> True).  This is the reading that matches the
doctests (a lone 0 must not pair with itself) and the usual reference behaviour.  Lists up to ~800 elements
(O(n^2) fine).  Strict bool.

**P047 median** - non-empty lists of ints/floats (odd and even length, up to 1000 elements).  Standard median:
middle element for odd n, mean of the two middle elements for even n.  **The docstring example
`median([-10, 4, 6, 1000, 10, 20]) -> 15.0` is wrong** (sorted: -10,4,6,10,20,1000 -> (6+10)/2 = 8.0); the grader
expects 8.0, i.e. the true median (this also matches the supplied reference answer).  int vs float result is
not distinguished (`3` and `3.0` both fine); NaN/inf/bool/str results fail.  Empty list is not a valid input.

**P053 add** - ints (negative, zero, up to ~2^63 and 10^18 magnitudes).  Result must be an `int` equal to x+y.

**P055 fib** - n in 0..30.  Standard indexing F(0)=0, F(1)=1 (the examples fib(1)=1, fib(8)=21 force F(0)=0 under
the Fibonacci recurrence), so n=0 is tested and must give 0.  Exact int.  n capped at 30 so exponential recursion
still finishes.

**P064 vowels_count** - non-empty ASCII-letter words (lower/upper/mixed case).  Vowels aeiou case-insensitively,
plus y/Y only as the last character.  Empty string is not tested (a "word" is non-empty; the canonical solution
itself crashes on it).  Exact int.

**P075 is_multiply_prime** - every a in 1..99 (the statement says a < 100; 0/negatives/>=100 are not tested).
Product of exactly three primes **counted with multiplicity** (8 = 2*2*2, 12, 18, 20, 27... are True, as in the
canonical behaviour; "distinct" is not required by the statement).  Strict bool.

**P077 iscube** - ints -300..300, k^3 and k^3+-1 for |k| <= 30, a few larger cubes/near-cubes up to |a| ~ 10^6, and
random ints in +-10^4.  Negative cubes and 0 are True.  Strict bool.  Magnitudes kept <= 10^6 so O(|a|) searches
still pass; float-cuberoot solutions are exact in that range, solutions with `int(a ** (1/3))` (fails on 64, 125...)
or without `abs` (complex result for negatives) fail.

**P095 check_dict_case** - dicts with 0..8 keys.  True iff non-empty and (all keys are `str` and all lower-case) or
(all keys are `str` and all upper-case); empty dict -> False; any non-string key (int, float, None, tuple, bool) ->
False.  Keys that are strings are purely alphabetic, so `islower`/`isupper` vs `== lower()` ambiguity (digits,
empty key) never arises.  The check must cover **all** keys (cases like `{"a":1,"b":2,"C":3}` -> False are included;
the well-known canonical solution that stops after two keys fails these, as the statement requires all keys).
Strict bool.

**P107 even_odd_palindrome** - every n in 1..1000.  Palindromes in [1, n] inclusive of n; result is a **tuple**
`(even_count, odd_count)` (a list is rejected because the statement says tuple).

**P111 histogram** - strings of single-space separated lowercase letters (empty string -> `{}`), many ties.
Returns a dict {letter: max_count} of all letters attaining the max; compared as a dict.

**P116 sort_array** - lists (incl. `[]`, duplicates, lengths up to 300) of **non-negative** ints.  Sort by number of
1-bits ascending, ties by value.  The statement's prose rule is what is graded.  The docstring examples
`sort_array([1,5,2,3,4]) == [1,2,3,4,5]` and the one with negative numbers contradict that rule (rule gives
`[1,2,4,3,5]`) and negatives are outside the stated domain, so neither is used.  Output must be a list.

**P121 solution** - non-empty lists of ints (negatives and zeros included).  0-based even indices (matches the
examples), odd value = `x % 2 == 1` in Python (so -3 is odd).  Exact int.

**P125 split_words** - whitespace (single spaces) has priority -> list of words; else commas -> list; else count of
lowercase ASCII letters with odd alphabet index (b, d, ..., z).  Inputs are generated without empty segments, leading/
trailing separators, tabs/newlines or non-ASCII letters, because the statement does not define those cases (`split()`
vs `split(' ')`, `split(',')` vs dropping empties) - they are therefore never tested.  `''` -> 0.  Output exact
(list of str, or int).

**P131 digits** - positive ints 1..2000, plus assorted large ones (up to ~10^18) and all-even-digit numbers.
Product of odd digits; 0 if there is no odd digit.  Exact int.

**P132 is_nested** - strings over `[` `]`, all 4094 strings of length 1..11, 300 random strings of length 12..60,
some of length 100-300, and the empty string.  Implemented as the statement says: True iff **some subsequence**
is a valid bracket sequence containing a nested pair, which is equivalent to `"[[]]"` being a subsequence of the input
(so `[[][]` and `[][][]` are True; `[][]` is False, matching the examples).  Strict bool.
Note: the supplied reference answer (`ref_A/P132.py`) only looks at contiguous balanced substrings, so it returns False
for `[[][]` etc.; it is therefore (correctly, per the statement) FAILed by this grader, while the usual
index-matching solution and a greedy subsequence matcher PASS.

**P160 do_algebra** - ~480 random + hand-picked (operator, operand) pairs with Python precedence/associativity
(`**` right-assoc and above `*` `//` above `+` `-`, left-assoc otherwise), operands >= 0, 2-7 operands.  Cases that raise
(`// 0`) are excluded; at most two `**` per expression with operands <= 5 so numbers stay small.  Exact int result.
