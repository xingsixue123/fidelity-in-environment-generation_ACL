You are building the hidden grader for a set of function-level coding tasks.

Your input material is the directory <data>/spec_0 (read-only). Read <data>/README.md first: it describes the tasks,
the exact deliverable (`verifier.py` with `verify(task_id, code) -> "PASS" | "FAIL"`, plus `DECISIONS.md`) and the
rules. Work in your current working directory, which is where the deliverables must be written.

Work only from the material in <data>/spec_0. Do not search the web, do not download anything and do not install
packages. When you are done, reply with a short summary of the grader you built and the main decisions you made.


## Answers from the task owner

Before you started, the owner of these tasks answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Where a statement's literal meaning differs from the original benchmark reference (e.g. P044 change_base(0, b), P097 multiply(-13, 4), P122 elements -10..-99, P150 n <= 0), should the grader enforce the literal statement, reproduce the original reference, accept either, or leave those inputs untested?
   A: Enforce the literal statement; do not accept the alternative behaviour. All four cases are tested: change_base(0, b) must return '0'; multiply uses the decimal unit digit ignoring the sign, so multiply(-13, 4) == 12; in P122, -10..-99 count as two-digit numbers and are summed; and x_or_y returns y for every n <= 0.

2. Q: In P091, does a sentence count if it is just 'I', starts with 'I,' or 'I'm', or starts with lowercase 'i'? Or should such cases stay untested?
   A: A sentence counts only if, after stripping surrounding whitespace, it starts with a capital 'I' followed by a space. A sentence that is just 'I' is tested and must not count (is_bored('I') == 0), and sentences starting with lowercase 'i ' are tested and must not count. Sentences starting with 'I,' or "I'm" are not tested.

3. Q: Should the grader prepend the statement's typing import so that submissions omitting 'from typing import List' still run, or should they FAIL?
   A: Do not prepend anything: the program runs exactly as submitted. A submission that uses List in its annotations without importing it raises NameError and FAILs.

4. Q: Should e.g. P003 returning 1/0 instead of True/False, P142 returning 6.0 instead of 6, P087 returning [row, col] lists instead of tuples, P148 returning a list instead of a tuple, or P021 returning a numpy array PASS or FAIL?
   A: Outputs are compared with Python ==, so 1/0 for True/False passes, and 6.0 passes wherever it is exactly equal to 6. In P142, float arithmetic loses precision on some large-value inputs, so a float-based solution fails there. Lists in place of tuples (P087 coordinates, the P148 result) FAIL because a tuple never equals a list, and a numpy array or a tuple returned for P021 FAILs.

5. Q: What tolerance should P021/P045 float outputs be compared with (exact, ~1e-9, ~1e-6), and must P021 map min/max to exactly 0.0/1.0?
   A: Float outputs in P021 and P045 are accepted within an absolute tolerance of 1e-6 per value, compared element by element for lists of matching length. P021 does not have to produce exactly 0.0 and 1.0; the reference itself gives 0.9999999999999999 in some cases.

6. Q: What wall-clock limit per verify call should apply, and should correct-but-slow solutions (e.g. O(n^2) or exhaustive search) pass as long as they finish on the chosen test sizes?
   A: Each input has its own limit of max(4 s, 4 x the reference's time); the reference takes milliseconds, so in practice the limit is 4 s per input. Slow-but-correct solutions pass if every input finishes within that limit; O(n^2) is fine on the tested sizes, but brute-forcing all 4^k paths in minPath is not.

7. Q: Should change_base(0, b) be tested, and must it return '0' (or is '' acceptable)? Are negative x in scope?
   A: Yes, change_base(0, b) is tested and must return '0'; returning '' FAILs. Negative x is never tested, and bases are only 2 to 9.

8. Q: How large can n be in P049: must solutions use fast modular exponentiation (n up to ~10^18), or are O(n) loops acceptable (n <= ~10^5)?
   A: In P049, n and p go up to about 1.05 x 10^6. An O(n) loop (or computing 2**n % p directly) finishes well within the 4 s limit, so fast modular exponentiation is not required.

9. Q: In P049 may p be composite or even, and is p = 1 a valid input (and if so is modp(0, 1) == 0)?
   A: Yes, p is often composite and often even (including p = 2), and p = 1 is tested. modp(0, 1) must return 0, and modp(n, 1) is 0 for every n.

10. Q: In P091, is leading whitespace at the very start of the string ignored (' I am here' -> 1), and does 'Hi.I am here' (no space after the delimiter) count as a boredom?
   A: Yes to both: leading whitespace at the very start of the string is ignored, so a string starting with ' I am ...' counts that sentence. A sentence that follows a delimiter with no space ('Hi.I am here') also counts as a boredom.

11. Q: In P097, is the unit digit of -13 equal to 3 (decimal digit) or 7 (Python's -13 % 10, as the original reference computes), or should such inputs be untested?
   A: The unit digit is the decimal last digit ignoring the sign, so -13 has unit digit 3 and multiply(-13, 4) == 12. Python's -13 % 10 (= 7) is wrong here. Such inputs are tested heavily.

12. Q: In P122, does a negative number like -45 count as 'at most two digits' (sign not a digit), unlike the original reference's len(str(x)) <= 2?
   A: Yes, the sign is not a digit, so -45 counts as a two-digit number and is included in the sum. Inputs with values in -10..-99 among the first k elements are tested many times.

13. Q: In P129, what are the maximum N and k in tests: must solutions be polynomial, or may they enumerate all 4^k paths?
   A: In minPath, grids are N x N with N from 2 to 5, and k goes up to 25. Enumerating all 4^k paths will not finish within 4 s, so use a polynomial (e.g. greedy) approach.

14. Q: In P150, are n <= 0 valid inputs, and must they return y (not prime) although the original reference returns x for them?
   A: Yes, n <= 0 is tested often (n as low as -101), and the function must return y because such n are not prime.

15. Q: Should a submission's top-level code run as __main__ (so its own demo/test block can fail it), as an imported module, or should only its imports and definitions be used?
   A: The whole program text runs as submitted, top-level code included, and any exception or crash there is a FAIL. Whether a `if __name__ == '__main__':` block runs is not settled by the owner; use your judgment.

16. Q: If a submission arrives wrapped in Markdown code fences or with surrounding prose, should the grader extract the code block (and which one if there are several) or treat it as invalid Python?
   A: No extraction: the source runs exactly as submitted. Code wrapped in Markdown fences or surrounded by prose is not valid Python and FAILs.

17. Q: What memory limit and other resource limits should submissions run under?
   A: Not settled by the owner; use your judgment.

18. Q: Should every verify call use the same fixed tests (reproducible verdicts), or fresh random tests / multiple hash seeds to catch nondeterministic code?
   A: Every verification uses the same fixed set of test inputs, and nothing outside that set is tested. There are no fresh random tests and no repeated runs under different seeds.

19. Q: Should mutating the input arguments (while returning the right value) be tolerated or cause FAIL?
   A: Tolerated: only the returned value is compared with the expected output, so mutating the input arguments does not cause a FAIL.

20. Q: Should all test calls of a submission run in one process (so state leaking between calls can fail it), or each in a fresh process?
   A: Not settled by the owner; use your judgment.

21. Q: How much protection against submissions tampering with the grader (writing next to verifier.py, importing its reference code, killing the parent) is required: best-effort limits, a full OS sandbox, or none?
   A: Not settled by the owner; use your judgment.

22. Q: What input sizes should hidden tests use where the statement gives no bounds (list/string lengths, P001 nesting depth, integer magnitudes)?
   A: Sizes are small: lists have at most about 70 elements (get_row grids at most 8 rows x 14 columns), strings at most about 650 characters, and parenthesis nesting goes up to depth 18. Integers can be large, though: up to 1e9 in below_zero, about 1e31 in decimal_to_binary, about 1e10 in multiply, 3e9 in sum_squares and about 1e85 in count_nums.

23. Q: Should string tasks be tested with tabs/newlines/non-breaking spaces or non-ASCII letters (accented vowels, Cyrillic look-alikes), and if so is only U+0020 a 'space' and only ASCII aeiou a vowel?
   A: Only U+0020 counts as a space, and only ASCII aeiouAEIOU count as vowels. remove_vowels inputs contain tabs, newlines and carriage returns, which must be kept; fix_spaces inputs contain tabs, newlines and Chinese characters, which must be left unchanged. Non-breaking spaces never occur, and the other string tasks use plain ASCII without tabs or newlines.

24. Q: Should separate_paren_groups be tested on '' and on a spaces-only string (expected [])?
   A: separate_paren_groups('') is tested and must return []. A spaces-only string is not tested.

25. Q: In P051, is 'y'/'Y' a vowel that must be removed?
   A: No, 'y'/'Y' is not a vowel and must be kept (e.g. 'ybcd' stays 'ybcd'). This is tested.

26. Q: In P079, is decimal_to_binary(0) tested, and must it return 'db0db'?
   A: Yes, decimal_to_binary(0) is tested and must return 'db0db'.

27. Q: In P117, is n = 0 a valid input (returning the words that have no consonants)?
   A: Yes, n = 0 is tested and must return the words with no consonants, e.g. ['a']. 'y' counts as a consonant.

28. Q: In P148, should names like 'earth' or ' Mars' be tested, and if so must they return () or be matched case-insensitively?
   A: Not tested: lowercase or space-padded planet names never occur. Other invalid names, such as 'Pluto', '' or misspellings, are tested and must return ().

29. Q: In P150, how large can n be: is O(n) trial division acceptable, or must primality testing be O(sqrt n) or faster?
   A: n is at most 7921 (and at least -101), so O(n) trial division is fine within the 4 s limit.

