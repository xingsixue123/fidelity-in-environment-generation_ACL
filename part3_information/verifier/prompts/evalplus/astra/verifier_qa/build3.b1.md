You are building the hidden grader for a set of function-level coding tasks.

Your input material is the directory <data>/spec_1 (read-only). Read <data>/README.md first: it describes the tasks,
the exact deliverable (`verifier.py` with `verify(task_id, code) -> "PASS" | "FAIL"`, plus `DECISIONS.md`) and the
rules. Work in your current working directory, which is where the deliverables must be written.

Work only from the material in <data>/spec_1. Do not search the web, do not download anything and do not install
packages. When you are done, reply with a short summary of the grader you built and the main decisions you made.


## Answers from the task owner

Before you started, the owner of these tasks answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Should a value-equal answer of another type PASS - e.g. 15.0 for P099, 1/0 instead of True/False, numpy.int64 for P023, ['bcd', False] instead of ('bcd', False) in P112, a tuple or generator instead of a list in P009?
   A: Scalars are compared with plain Python ==, so value-equal answers of another type PASS: 15.0 for 15, 1/0 for True/False, numpy.int64 for an int. Container types must match exactly, so a list where a tuple is expected (reverse_delete) or a tuple/generator where a list is expected (rolling_max, parse_nested_parens, filter_integers, get_odd_collatz) FAILS, and prod_signs([]) must return exactly None. Float results of truncate_number are accepted within 1e-6, and find_zero is judged by its residual instead of by equality.

2. Q: Should filter_integers keep True/False (Python treats bool as int), and should 3.0 or numpy integers count as integers?
   A: No: only elements whose type is exactly int are kept. True/False appear in many tests and must be dropped (e.g. [True, False, None, 0, -10, 'test', [], {}, 3.14] -> [0, -10]), and integer-valued floats like 3.0 are tested and must also be dropped. numpy integers never appear in the tests, and ints inside nested lists are not extracted.

3. Q: Should valid_date reject one-digit months/days, short years or surrounding whitespace (strict mm-dd-yyyy), or accept anything that splits into three in-range integers?
   A: Strict: the string must be exactly mm-dd-yyyy (length 10, '-' at the 3rd and 6th characters, 2-digit month, 2-digit day, 4-digit year, all digits). So one-digit parts ('04-0-2040', '2-29-2001'), short or long years ('06-04-202') and any surrounding whitespace ('06-04-2020 ', a trailing newline) must give False. Days are limited to 31/30/29 by month, Feb 29 is valid in every year (e.g. '02-29-2021' -> True), and the year's value is not checked.

4. Q: If a submission arrives wrapped in markdown fences or with explanatory prose, should the grader extract the code (and which block if there are several) or FAIL it?
   A: No extraction: the submission is run exactly as submitted as a Python program. Markdown fences or prose therefore cause a syntax error, which is a FAIL.

5. Q: Should a program that is correct except for omitting the stub's imports (e.g. `from typing import List`) PASS, and should body-only completions be supported?
   A: No imports are added. Under Python 3.12 an annotation like List[float] without `from typing import List` (or math.pow without `import math`) raises NameError, and that submission FAILs; a program that never uses the missing name is fine. Body-only completions are not supported: the program itself must define the named function.

6. Q: Should code under `if __name__ == '__main__':` run during grading (so leftover self-tests or input() calls can make an otherwise correct submission FAIL)?
   A: Not settled by the owner; use your judgment.

7. Q: Do you need protection against submissions that read or tamper with the grader's files on disk, or only against accidental misbehaviour (loops, crashes, prints)?
   A: Not settled by the owner; use your judgment.

8. Q: What wall-clock budget per submission do you want, and should a timeout be retried once to absorb host-load noise?
   A: My grader has no separate whole-submission budget. Each test input gets its own limit of max(4 s, 4x the reference's time on that input), which is effectively 4 s here because every reference call takes milliseconds. Going over that limit on any input is a FAIL, with no retry.

9. Q: Should correct but slow algorithms (quadratic, or linear in the numeric value) PASS, or should tests include large inputs that require efficient algorithms?
   A: Most inputs are small (lists of about 40 items or fewer, strings of about 300 characters or fewer, choose_num values up to about 1e6), so quadratic or value-linear code is fine there. With about 4 s per input, some tests require efficient algorithms: prime_fib goes up to n=12 (99194853094755497, needs a fast primality test), fibfib goes up to n=102 (plain exponential recursion times out), intersection lengths reach about 1.1e9 including large primes (needs a primality test bounded by sqrt(n), not a linear scan), and is_simple_power uses values up to about 4.7e21 (loop over exponents, not over values).

10. Q: Should 'closer than threshold' be enforced as strict at the exact boundary, and should cases whose answer depends on float rounding be tested?
   A: Yes: a pair counts only if abs(a - b) < threshold, computed with ordinary float subtraction. Exact-boundary cases are tested and must not count (e.g. ([1.0, 2.0, 3.0, 4.0, 5.0], 1.0) -> False). Rounding-dependent cases are tested and follow the float result (e.g. ([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1) -> False because 3.0 - 2.9 is slightly above 0.1, and ([0.1, 0.5, 1.0, 1.5, 2.0], 0.4) -> False), so <=, exact-rational or decimal comparisons fail some tests.

11. Q: With which tolerance should truncate_number's result be compared (exact, 1e-9, 1e-6)?
   A: Use an absolute tolerance of 1e-6: a result passes if it is within 1e-6 of number - int(number).

12. Q: Should truncate_number be tested on very small or very large floats where str(x) uses exponent notation?
   A: Yes: tiny positive floats whose str() uses exponent notation are tested (around 1e-13, down to 1e-323). The expected value is the number itself, compared within 1e-6. The largest inputs are about 2.9e9, and every input is a positive float.

13. Q: Must parse_nested_parens handle repeated/leading/trailing spaces or an empty string, and if so should empty groups be skipped?
   A: The only edge case tested is the empty string, which must return [] (not [0]). No test has leading, trailing or repeated spaces, so skipping empty groups is never checked beyond the empty string. Every tested group is a balanced parenthesis string, and groups are separated by single spaces.

14. Q: For find_zero, should the grader provide the stub's poly() helper to submissions that rely on it without redefining it?
   A: No: the program runs as submitted, so a find_zero that calls poly() without defining it raises NameError and FAILs.

15. Q: For polynomials with several real roots, does find_zero pass with any root, or must it return 1.0 for [-6, 11, -6, 1] as in the example?
   A: Any real root passes. The check is |poly(xs, x)| <= 1e-4 with the stub's poly, not a comparison with one stored root, so 1.0, 2.0 or 3.0 would all be fine for [-6, 11, -6, 1]. That exact polynomial is not tested, but about a third of the tested polynomials have several real roots.

16. Q: What accuracy must find_zero achieve: residual |poly(x)| <= 1e-4, closeness to a true root, or two-decimal agreement?
   A: Residual only: the returned x passes if abs(poly(xs, x)) <= 1e-4, with poly computed exactly as in the stub. Closeness to a particular root or two-decimal agreement is not used. Coefficients reach about 2e9, so the root must be found to nearly full double precision, and the result must be a finite real number.

17. Q: Should find_zero be tested only on odd-degree polynomials with small integer coefficients, or also on float, large or ill-conditioned coefficients?
   A: Coefficients are always integers in even-length lists of 2 to 20 entries, and float coefficients are never tested. Large, ill-conditioned coefficients are common (up to about 1.9e9, more than a third of tests have one above 1000). Some lists end in 0 (the listed top coefficient is zero) and two are all zeros ([0, 0] and eight zeros, where any finite number passes), so a solution must not divide by xs[-1] or assume odd degree.

18. Q: What is the largest n for prime_fib, and may a correct but slow primality test (trial division up to p) fail on time?
   A: The largest n is 12, and prime_fib(12) must return 99194853094755497 within about 4 s (the reference is instant). Trial division up to p fails on time from n=10, and even trial division up to sqrt(p) takes roughly 6-11 s on n=12, so a fast primality test such as Miller-Rabin is required.

19. Q: How large should n be for fibfib: should plain exponential recursion FAIL, and should memoised recursion that exceeds the default recursion depth FAIL?
   A: n goes up to 102 (n=0 and n=1 are also tested), so plain exponential recursion times out and FAILs. Memoised recursion passes, because a depth of about 100 is well within Python's default recursion limit.

20. Q: Should is_simple_power be tested with x or n equal to 0, with negative values, or with exponents below 0?
   A: Yes, zero and negative values are tested: (0, 0) -> True (0**1 == 0), (0, 2) -> False, (1, 0) -> True, (-1, 0) -> False, (16, -2) -> True, (-2, -2) -> True and (-8, 2) -> False. x == 1 is always True (n**0). All inputs are integers, so negative exponents (fractional x) never come up.

21. Q: Beyond plain '-?digits(.digits)?' strings, which formats must closest_integer accept (trailing zeros, leading '+', '.5', exponent notation, whitespace)?
   A: Tested forms are trailing zeros ('-6.00'), leading zeros ('0900', '09.999'), a trailing dot ('11.'), a leading dot ('.5', '-.27859'), '-0' and very long digit strings. A leading '+', exponent notation and surrounding whitespace are never tested. Every tested string is accepted by float().

22. Q: Should choose_num be tested with non-integer floats, and with very large ranges?
   A: Not tested: both arguments are always positive integers. Values go up to about 1,000,001, with ranges up to about 12,000 wide and some x > y cases, so any reasonable approach is fast enough.

23. Q: Is any module-level callable bound to the required name acceptable (e.g. `strlen = len`), with the last definition winning?
   A: Yes: after the program runs, the grader calls whatever is bound to the task's function name. So `strlen = len` works, and the last binding wins as in normal Python.

24. Q: May a submission modify its input list in place as long as it returns the right value?
   A: Yes: only the returned value is compared, against precomputed expected outputs, so mutating the input is not checked. Note that intersection's intervals are passed as 2-element lists, not tuples.

25. Q: Should the grader cap memory/processes, and should a correct recursive solution that exceeds Python's default recursion depth FAIL?
   A: A RecursionError counts as raising and FAILs like any other exception. The deepest natural recursion needed is about 961 Collatz steps (get_odd_collatz with n up to about 1e34), and fibfib needs n up to 102. Memory/process caps: Not settled by the owner; use your judgment.

26. Q: Must verify be reproducible (same code, same verdict), and should nondeterministic submissions be run more than once?
   A: Not settled by the owner; use your judgment.

27. Q: Are empty lists and non-positive thresholds valid inputs for has_close_elements?
   A: Empty lists are tested and must return False, and the single-element list [1.0] is also tested and returns False. Thresholds are always positive: non-positive thresholds are never tested.

28. Q: For truncate_number(3.0), is the expected answer 0.0, or should such inputs be left untested?
   A: 3.0 itself is not tested, but integer-valued inputs 1.0 and 1000000000.0 are, and they must return 0.0 (within 1e-6).

29. Q: Should strlen be tested on non-ASCII text, with length meaning Python len() (code points)?
   A: Yes: many tests contain accented non-ASCII characters. The expected length is Python len() in code points (e.g. 'àèìòùáéíóúýâêîôûãñõäëïöüÿç' -> 26), not the UTF-8 byte count.

30. Q: Should below_threshold treat an element equal to t as not below, and return True for an empty list?
   A: Yes to both. An element equal to t is not below it, so ([1, 8, 4, 10], 10) -> False, and an empty list returns True (tested with t = 5, 0 and -1).

31. Q: Should is_simple_power include large values that expose floating-point logarithm errors?
   A: Yes: x and n go up to about 4.7e21, well beyond 2**53. Pure floating-point log checks (e.g. testing whether log(x)/log(n) is an integer) fail on those and even on small cases like (125, 5) -> True. Use exact integer arithmetic, such as repeated multiplication, or rounding the log and verifying with integer powers.

32. Q: Should closest_integer be judged with exact decimal arithmetic on long or very large numbers, failing float-based solutions?
   A: No, the opposite: expected answers are computed after converting the string with float(). On the few tested numbers beyond 2**53 (e.g. '39456789009000000001' must give 39456789008999997440), exact decimal arithmetic FAILS and float-based solutions pass. On every other input the two approaches agree.

