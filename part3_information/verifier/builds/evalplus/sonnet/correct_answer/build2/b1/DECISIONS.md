# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. It never raises: any internal error gives "FAIL".

## Mechanism (all tasks)

* Each `verify` call starts **one** subprocess (`sys.executable -I`, new session, stdin/stdout/stderr = /dev/null, cwd = a fresh temp dir).
  The limits are a hard wall-clock timeout (10 s, 15 s for P039), `RLIMIT_CPU`, `RLIMIT_AS` = 4 GB and `RLIMIT_FSIZE` = 64 MB.
  The whole process group is SIGKILLed afterwards and the temp dir is removed. A normal call takes well under 1 s, and the worst case (hang or timeout) is 15 s.
* The child receives only the **inputs**. It runs the submission, calls the function on every input and writes the results as tagged JSON.
  The tags keep `bool`/`int`/`float`/`str`/`list`/`tuple`/`None` distinct. Every comparison with the expected values happens in the parent.
* The expected values come from my own reference implementations in `verifier.py`, written from the statements and not copied from the supplied solutions.
  Test inputs are generated deterministically (fixed seeds) from hand-picked edge cases plus random cases.
* The submission is executed with `__name__ == "solution"`, so `if __name__ == "__main__":` blocks do not run. Prints are discarded.
  Syntax errors, import errors, a missing or non-callable function, an exception on any case, a timeout or a crash all give FAIL.
* The statement header is supplied as a prelude. `from typing import *` is available for P000, P006, P009 and P022, whose stubs import typing.
  For P032 the statement's `poly` (with `import math`) is predefined, so a submission may call it without redefining it. A submission's own definitions override it.
* Output comparison is **type-strict**:
  * bool results must be real bools, and int results must be `int` (not `bool`, not `float`).
  * Lists must be lists, tuples must be tuples, and `None` must be `None`.
  * Where a float is expected, an int or float is accepted, compared with the tolerance stated below.
  * numpy scalars are tolerated, because they are mapped to int/float/bool.
* Every case must be right: one wrong answer, exception or timeout makes the whole submission FAIL.
* Inputs are fresh copies for every call, so a submission that mutates its argument cannot affect later cases.

## Per-task decisions

| Task | Valid inputs tested | Expected / comparison | Notes |
|---|---|---|---|
| P000 `has_close_elements` | Lists of floats, some exact ints (0–200 elements), threshold ≥ 0. Includes `[]` and single-element lists, close pairs that are not adjacent in the list, and exactly representable boundary cases such as `[1.0, 2.0], 1.0`. | bool. True iff some pair has `abs(a-b) < threshold` (strict). | `<=` is rejected through the equal-difference cases. |
| P002 `truncate_number` | Non-negative floats up to about 9e4, with up to 9 decimals, plus integral floats such as `5.0`. | float equal to `x - floor(x)` within abs 1e-9. | The tolerance accepts a string-based decimal extraction. Rounding to 2 decimals, `x - round(x)` and similar are rejected. |
| P006 `parse_nested_parens` | Well-formed groups separated by **single** spaces, including very deep ones (up to 300 pairs). | `list[int]` of maximum depth per group. | The empty string and repeated, leading or trailing spaces are not tested, because the statement is silent. |
| P009 `rolling_max` | Int lists, including `[]`, negatives, duplicates and 2000 elements. | `list[int]`. | `[]` gives `[]`. |
| P022 `filter_integers` | Mixed lists of ints (including negative and huge), non-integral floats, strings, `None`, lists, dicts and tuples. | `list[int]` keeping only values whose type is `int`. | `bool` values and integral floats such as `5.0` are **not** tested, because the statement does not settle them. |
| P023 `strlen` | Strings, including empty, whitespace, unicode and astral-plane characters, and a 100 000-character string. | int equal to `len(s)` (code points). | |
| P032 `find_zero` | Even-length coefficient lists with a non-zero leading coefficient. Includes the two doctests and 100 HumanEval-style random lists (ints in [-10,10], length 2–8). Also lists with ints up to ±20 (length ≤ 10), floats, and lists whose root is far from 0 (`[-1000,1]`, `[123456,1]`) or has zero derivative at 0 (`[-8,0,0,1]`, `[7,0,0,0,0,0,0,1]`). | Any root is accepted. The returned `x` must be a finite real number with `abs(poly(xs,x)) < 1e-4 + 1e-10*sum(abs(c_i)*abs(x)^i)`. The residual is evaluated by the grader with the statement's `poly`. | A fresh copy of `xs` is passed each call. The check does not depend on the submission's own `poly`. |
| P039 `prime_fib` | `n = 1..11` (the 11th term is 2971215073). | Exact int from the list 2, 3, 5, 13, 89, 233, 1597, 28657, 514229, 433494437, 2971215073. | The list was cross-checked against an independent trial-division generator. `n ≥ 12` is not tested: the term is 17 digits, and trial division is infeasible for the straightforward approach. Timeout is 15 s. |
| P052 `below_threshold` | Int lists (a few floats), including `[]`, with ints as `t`. Many cases have `t` equal to an element or to max±1. | bool, `all(x < t)` (strict). | The empty list gives True. |
| P063 `fibfib` | `n = 0..60`, plus 75, 100, 150, 200, 250. | Exact (big) int. | The statement asks for an *efficient* computation, so exponential recursion times out and FAILs, while memoised recursion and iteration pass. `n ≤ 250` keeps memoised recursion inside the default recursion limit. |
| P076 `is_simple_power` | Integers x ≥ 1 and n ≥ 1 (the full grid x ≤ 69, n ≤ 8, plus large powers up to about 1e12, neighbours of powers, and powers of powers). | bool: exists an int k ≥ 0 with `n**k == x`. In particular `x == 1` is True for every n, and for n == 1 the answer is `x == 1`. | n ≤ 0 and x ≤ 0 are not tested. Float-log solutions that mis-round (e.g. `3**20`) are correctly rejected. |
| P099 `closest_integer` | Decimal strings (ints, 1–4 decimals, negative, ties `.5` and `.50`), at most 12 integer digits, never with long digit strings near a tie. | `int` computed with `Decimal` ROUND_HALF_UP (half away from zero). | Python's banker's `round` fails on `2.5`/`-2.5`, `0.5` and similar. A float result or a string result fails. Scientific notation and surrounding whitespace are not tested. |
| P102 `choose_num` | Positive ints. All pairs in 1..12 (including x > y), larger random pairs (width ≤ 1e5, plus x up to 1e12 with width ≤ 3). | int. Largest even number in `[x,y]` (inclusive), else -1. | x or y equal to 0 and floats are not tested. |
| P112 `reverse_delete` | Strings (small alphabets, so palindromes are common), including `""` for s and/or c, repeated characters in c, upper/lower case, and strings of 20–60 chars. | A `tuple` of (`str`, `bool`). The result string is s without any character found in c, and the bool says whether it is a palindrome. | The empty result counts as a palindrome. A list result is rejected, since the statement says tuple. |
| P123 `get_odd_collatz` | n = 1..200, plus larger values (27, 97, 871, 6171, 77671, 837799, 10^6, 999999, powers-of-two-adjacent). | Sorted `list[int]` of the odd terms of the Collatz sequence, including n if odd and always 1. | `n = 1` gives `[1]`. |
| P124 `valid_date` | Strings of the exact form `mm-dd-yyyy` (zero-padded 2/2/4 digits, years 1000–9999), valid and invalid, plus clearly malformed strings (wrong separators, no separators, `yyyy-mm-dd`, `""`, letters, extra or missing parts). | bool. The rules are applied **literally**: month 1–12; day 1–31 for 1,3,5,7,8,10,12; 1–30 for 4,6,9,11; 1–29 for February. | February 29 is valid in **every** year (`02-29-2001` → True), because the statement fixes 29 as the limit without any leap-year rule. Real calendar validation is therefore rejected. Non-padded forms (`6-4-2020`), surrounding whitespace, years that are not four digits, and year `0000` are not tested, because the statement is ambiguous about them. Malformed input must return False and must not raise. |
| P126 `is_sorted` | Non-negative int lists: sorted with each value 1–2 times, sorted with some value ≥ 3 times, random lists, sorted lists with one adjacent swap, `[]`, one-element lists and all the docstring examples. | bool. True iff the list is non-decreasing and no value occurs more than twice. | An empty list gives True. |
| P127 `intersection` | Pairs of integer intervals given as tuples with start ≤ end. Negative bounds, disjoint, touching, identical and nested intervals. Intersection lengths 0–40 systematically, random lengths up to about 1e6, and 1000003 (prime) / 1000004. | `"YES"` / `"NO"` (str). The length is `min(ends) - max(starts)`. YES iff the length is a prime ≥ 2. | A touching intersection has length 0, and a disjoint pair gives NO. |
| P128 `prod_signs` | Non-empty int lists (zeros, negatives, large values, up to 200 elements) and `[]`. | `None` for `[]`. Otherwise `int` equal to `sum(abs) * product(sign)`. | The result is 0 whenever the list contains a 0. |
| P135 `can_arrange` | Lists of **distinct** ints (the statement guarantees no duplicates), including `[]`, a single element, sorted lists and random permutations up to 500 elements. | int. The largest index i ≥ 1 with `arr[i] < arr[i-1]`, else -1. | `[]` gives -1, since no element qualifies. |

## Notes on the supplied reference answers

Running the supplied `ref_A` solutions through this grader gives PASS for 18 of 20 tasks. The two FAILs follow the statements, not the references:

* **P032**: the reference `find_zero` is not a root finder (`find_zero([1, 2])` returns 3, but the docstring says -0.5).
* **P124**: the reference uses 29 days for April (its table is `[31,29,31,29,31,30,...]`), so `valid_date('04-30-2020')` is False, while the statement allows up to 30 days for month 4.

## Self-test

`selftest/cases.py` and `selftest/run.py` hold 112 programs: correct alternative solutions and deliberately wrong mutants (off-by-one, wrong types, naive recursion, hangs, syntax errors, missing function and so on).
Run `python3 selftest/run.py`. All 112 give the intended verdict.
