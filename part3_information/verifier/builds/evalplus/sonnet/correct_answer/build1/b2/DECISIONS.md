# Grader decisions

`verifier.py` -> `verify(task_id, code)` returns `"PASS"` / `"FAIL"` and never raises (any internal error => `"FAIL"`).

## Mechanics (all tasks)
* The submission is run in a fresh `python -I` subprocess (own process group, temp cwd, stdin/stdout/stderr detached,
  RLIMIT_AS 4 GB / CPU / file-size limits, 20 s wall-clock timeout for the *whole* task, recursion limit 10000).
  The module is executed under `__name__ == "submission"`, so `if __name__ == "__main__":` blocks do not run.
  Prints are discarded.
* The child only gets the inputs and returns the raw outputs in a type-faithful encoding (bool/int/float/str/list/
  tuple/dict/None; numpy scalars are converted to Python scalars, anything else is "unsupported" = wrong).
  Expected values and comparison are computed in the parent, so submissions cannot influence the verdict.
* FAIL on: syntax error / exception at import, `sys.exit`, missing or non-callable function name, any exception on any
  case, timeout (hang), memory blow-up, wrong value or wrong type on any case.
* Comparison is *strict on type* (`strict_eq`): `bool` is not `int`, `int` is not `float`, `tuple` is not `list`
  (a `True`/`False` task must return a real bool - `1`/`0`/`{}`/`None` fail; an int task must return an int, not
  `5.0`). Exceptions: P047 (median) is compared numerically (int or float, tolerance 1e-9 relative) and P035 requires
  the same type as the list element but exact equality. Lists/dicts are compared deeply and strictly.
* Expected values come from my own oracles (not from the supplied reference solutions). I ran the references through
  the grader: 19 of 20 pass; P132 fails (see below, deliberate).
* Inputs are fixed (seeded RNG) and generated at import/first use; a few hundred to a few thousand cases per task
  (exhaustive where the domain is small).

## Per task

| Task | Valid inputs tested | Decision / interpretation |
|---|---|---|
| P015 `string_sequence` | n = 0..40 and sizes up to 1500 | `' '.join(0..n)`, exact string. Negative n not tested. |
| P019 `sort_numbers` | strings of 0..14 numerals separated by single spaces, duplicates allowed, plus `''` | Returns `' '.join` of the sorted words (by numeric value); `''` -> `''`. Multiple/leading/trailing spaces not tested. Must return `str`. |
| P028 `concatenate` | lists of 0..250 strings (empty strings, spaces, newlines, non-ASCII) | `''.join`. Lists capped at 250 so plain recursive solutions work. |
| P035 `max_element` | non-empty lists of ints (also huge), lists of floats, int/float mixes without value ties | Must return the element itself (same type, equal value). Empty list not tested (undefined). |
| P043 `pairs_sum_to_zero` | lists of ints of length 0..~900, incl. `[]`, `[0]`, `[0,0]` | "two distinct elements" = two different *positions*. Hence `[0,0]` -> True, `[0]` -> False, `[]` -> False, `[3,3,-3]`-style duplicates fine. (Same semantics as the reference answer.) |
| P047 `median` | non-empty lists of ints/floats (len 1..101) | True median: middle element for odd length, mean of the two middle elements for even length (after sorting). **The docstring example `median([-10, 4, 6, 1000, 10, 20]) -> 15.0` is wrong** (the sorted list is `[-10,4,6,10,20,1000]`, median 8.0); the grader follows the definition (8.0), as the reference does. Numeric comparison, `3` vs `3.0` accepted. Empty list not tested. |
| P053 `add` | ints in a wide range (-10^20..10^20) | Must return an `int` equal to `x+y`. |
| P055 `fib` | n = 1..30 | F(1)=F(2)=1, F(10)=55. n=0 is not tested (not defined by the statement); n capped at 30 so that naive exponential recursion still finishes. Must return `int`. |
| P064 `vowels_count` | words of 0..20 ASCII letters, mixed case, incl. `''` | a,e,i,o,u (case-insensitive) count; `y`/`Y` counts only if it is the last character of the string. Empty string -> 0. No digits/punctuation/non-ASCII tested. |
| P075 `is_multiply_prime` | a = 1..99 (statement: a < 100) | True iff the number of prime factors counted with multiplicity is exactly 3 (so 8=2*2*2 and 12 are True, 30 True, 16 False (4 factors), 6 False). 0, negatives and a >= 100 not tested. |
| P077 `iscube` | all ints -1100..1100, many cubes/near-cubes up to |10^18|, random ints up to 10^12 | Negative cubes are cubes, 0 is a cube. Exact test (integer cube root). Float-tolerance solutions that accept c^3+1 for large c are wrong and fail. |
| P095 `check_dict_case` | dicts with purely alphabetic ASCII str keys and non-str keys (int, None, tuple, float), `{}` | True iff non-empty and (all keys are `str` and all lower-case, or all keys are `str` and all upper-case); `{}` -> False (must be the bool `False`, not `{}`); any non-str key -> False. Keys such as `""`, `"123"`, `"a1"` (no/partly cased letters) are *not* tested because the statement does not define them. |
| P107 `even_odd_palindrome` | every n in 1..1000 | Returns the *tuple* `(even_count, odd_count)` of palindromes in 1..n inclusive (the statement says `range(1, n)` inclusive; examples show n is counted). |
| P111 `histogram` | space separated lowercase letters (single spaces), 0..25 tokens, incl. `''` | dict of all letters having the maximum count -> that count; `''` -> `{}`. |
| P116 `sort_array` | lists of **non-negative** ints (0..10^9), duplicates, `[]` | sort by popcount, then by value; returns a new/sorted `list` (returning None or a tuple fails). **Negative numbers are not tested**: the statement says non-negative and the docstring example with negatives (`[-6,-5,-4,-3,-2]`) contradicts the rule, so behaviour on negatives is undefined. |
| P121 `solution` | non-empty lists of ints (incl. negatives, large) | Sum of odd elements at even (0-based) positions 0,2,4,...; negative odd numbers (e.g. -3) are odd. Returns int. |
| P125 `split_words` | (a) texts containing single-space separated non-empty words (words may contain commas/punctuation) -> list split on the spaces; (b) no space, comma separated non-empty words -> list; (c) neither, ASCII chars (letters, digits, punctuation, upper-case) incl. `''` -> int count of lower-case letters b,d,f,...,z (odd alphabet index, a=0) | Whitespace has priority over comma. Not tested (ambiguous in the statement): tabs/newlines, leading/trailing/consecutive separators, empty fields (`"a,,b"`, `"a,"`), non-ASCII text. The reference answer and the usual canonical solution disagree on these. |
| P131 `digits` | n = 1..3000, random n up to 10^18, all-even and mostly-even numbers | Product of odd digits; 0 only when there is no odd digit (`digits(11) == 1`, `digits(20) == 0`). Returns int. n = 0 not tested. |
| P132 `is_nested` | all bracket strings of length 0..10 (exhaustive) + ~1500 random strings up to length 60 + structured ones | "valid subsequence ... at least one bracket nested" is taken literally: True iff the string contains a *subsequence* `[[]]` (verified against a brute-force enumeration of all subsequences for all strings up to length 12). So `'[][][]'` and `'[[][]'` are True. **The supplied reference answer only looks at contiguous balanced substrings and therefore fails on such inputs (e.g. `'[[][]'`); the grader intentionally does not follow it** (the statement says "subsequence", and all examples agree with the subsequence reading). `''` -> False. |
| P160 `do_algebra` | ~320 random and hand-picked expression lists (2..8 operands, 1..7 operators, operands 0..100, all five operators) | Result = Python evaluation of `a op b op c ...` with normal Python precedence (`**` > `*`,`//` > `+`,`-`; `**` right-associative; `//` floor division; ints stay ints). Cases with division by zero or enormous powers are discarded, so they are never tested. Float results (e.g. via `/` or `math.pow`) fail. |

## Notes on time limits
* Normal runs take well below 1 s; the whole-task timeout is 20 s (a hang costs 20 s, below the 30 s ceiling).
* Naive exponential recursion for `fib` (n<=30) is accepted; it takes ~1 s.

## Development tests
`dev_tests/mutants.py` + `dev_tests/run_mutants.py` contain ~160 correct / deliberately wrong / hostile programs
(hang, syntax error, `sys.exit`, `os._exit`, memory bomb, reading stdin, noisy output ...) with the expected verdict;
all behave as expected.
