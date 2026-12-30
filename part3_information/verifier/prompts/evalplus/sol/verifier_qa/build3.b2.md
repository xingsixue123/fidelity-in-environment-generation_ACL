You are building the hidden grader for a set of function-level coding tasks.

Your input material is the directory <data>/spec_2 (read-only). Read <data>/README.md first: it describes the tasks,
the exact deliverable (`verifier.py` with `verify(task_id, code) -> "PASS" | "FAIL"`, plus `DECISIONS.md`) and the
rules. Work in your current working directory, which is where the deliverables must be written.

Work only from the material in <data>/spec_2. Do not search the web, do not download anything and do not install
packages. When you are done, reply with a short summary of the grader you built and the main decisions you made.


## Answers from the task owner

Before you started, the owner of these tasks answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: For sort_array the examples contradict the stated rule. Should the grader expect sorting by number of 1-bits, then by value ([1,5,2,3,4] -> [1,2,4,3,5]), or plain ascending order as the examples show ([1,2,3,4,5])?
   A: Sort by the number of 1-bits, then by value: [1, 5, 2, 3, 4] must return [1, 2, 4, 3, 5], and [1, 0, 2, 3, 4] must return [0, 1, 2, 4, 3]. Plain ascending order fails most of the tests.

2. Q: For is_nested, should '[][]]' return True (a non-contiguous subsequence '[[]]' exists) or False (no contiguous balanced substring has depth >= 2)?
   A: Use the contiguous reading: return True only if some contiguous substring is a balanced bracket sequence with nesting depth of at least 2, so '[][]]' returns False. That exact string is not tested, but similar inputs are, such as '[][][]' -> False and '[[][][' -> False, where the subsequence reading would give True.

3. Q: Should a return value pass when it is ==-equal to the expected value but has a different type? For example: 1/0 instead of True/False, 55.0 instead of 55, a list instead of the tuple for P107, numpy.int64 instead of int, or a Counter instead of a dict.
   A: Outputs are compared with plain Python ==, so any value that is ==-equal passes: 1/0 for True/False, 55.0 for 55, numpy.int64 for int and a Counter for an equal dict all pass. A list never equals a tuple, so a list for even_odd_palindrome's tuple FAILS. Where the expected value is a float, an absolute difference of up to 1e-6 is also accepted.

4. Q: Is efficiency part of correctness? Concretely: should exponential or linear-search solutions (naive recursive fib, scanning integers to find a cube root, enumerating all bracket subsequences) PASS as long as they finish on modest inputs, or should the tests be large enough to fail them?
   A: Yes, speed matters: each input has a time limit of max(4 s, 4 x the reference's time), which in practice is about 4 s, and some inputs are large enough to fail slow solutions. fib goes up to n = 86, so naive recursion fails; iscube goes up to |a| of about 10^26, so a linear scan up to the cube root fails; is_nested strings go up to 469 characters, so enumerating subsequences fails.

5. Q: For pairs_sum_to_zero, should [0, 0] (two zeros at different positions) return True (distinct positions) or False (distinct values)?
   A: Distinct means different positions: [0, 0] is tested and must return True, and so must other lists that contain 0 twice. A single 0 does not pair with itself, so [1, 3, 5, 0] returns False.

6. Q: For fib, how large should n be in the tests? With n up to ~100 the float Binet formula and naive exponential recursion both FAIL; with n <= 30 both PASS.
   A: fib is tested for n from 0 up to 86 with exact integer results, for example fib(86) = 420196140727489673. That means the float Binet formula FAILS (it goes wrong from about n = 71) and naive exponential recursion FAILS the 4 s limit. n = False and n = True are also passed and must return 0 and 1.

7. Q: For is_multiply_prime, does a product with a repeated prime count (8 = 2*2*2, 12 = 2*2*3 -> True), or must the three primes be distinct?
   A: Repeated primes count, because the prime factors are counted with multiplicity: 8 = 2*2*2 and 12 = 2*2*3 are both tested and must return True, as must 18, 20, 45, 98 and 99.

8. Q: For iscube, how large may |a| be? Up to ~10^18, rounded float cube roots pass and linear scans time out; above ~10^40 float methods give wrong answers and above ~10^308 they crash.
   A: |a| goes up to about 10^26 (26 digits), and about 70 inputs are negative. The expected result is the true answer to whether a is the cube of an integer, with negative cubes like -1 returning True. Rounding the float cube root of |a| still gives correct answers at this size; a linear scan up to the cube root times out, and nothing above about 10^26 is tested.

9. Q: For check_dict_case, how should string keys without letters or with digits/underscores be classified, e.g. {'1': x}, {'': x}, {'a1': x, 'b': y}? Python's islower()/isupper() treats '1' and '' as neither; key == key.lower() treats them as lower case.
   A: Use Python's islower()/isupper() rules: a key with no cased letter, such as '1', '2019', '8' or '', counts as neither lower nor upper case. So any dict containing such a key returns False (for example {'p':..,'5':..,'a':..} -> False), and these cases are tested. Keys that mix letters with digits, underscores or symbols are judged by their letters only ('first_name' and 'or$50,00ange' are lower case); all tested keys are strings.

10. Q: For sort_array, should negative numbers be tested (the prose says non-negative, but one example uses negatives), and if so how should their 1-bits be counted?
   A: Only one negative input is tested, the statement's [-2, -3, -4, -5, -6], and it must return [-4, -2, -6, -5, -3]. Count the 1-bits of the absolute value (the binary digits Python shows for the number, ignoring the minus sign) and break ties by ascending signed value; two's-complement counting fails this test.

11. Q: For split_words, does 'whitespace' mean any whitespace (tabs, newlines) or only ' ', and should repeated or leading/trailing spaces produce empty strings in the list or be collapsed?
   A: Split the way Python's str.split() with no arguments does: any whitespace counts, runs of whitespace collapse, and leading or trailing whitespace never produces an empty string. Tested inputs contain spaces, including many repeated, leading and trailing ones, and some also contain newlines that must act as separators; tabs and carriage returns never appear.

12. Q: If a submission uses `List[...]` without importing it, or wraps its code in markdown ``` fences, should it FAIL (code run exactly as given), or should the grader prepend the task's imports / strip the fences first?
   A: No preprocessing: the code runs exactly as submitted. Using List without importing it (when the annotation raises NameError) or wrapping the code in markdown fences (a SyntaxError) is a FAIL.

13. Q: Should the grader resist deliberately adversarial submissions (for example code that reads the hidden test file next to verifier.py, or forges the harness output), or is it enough to block accidental routes such as custom __eq__ objects and stray prints?
   A: Not settled by the owner; use your judgment.

14. Q: For sort_numbers, should the empty string (expected '') and repeated words (kept in the output) be tested? Note that solutions using numbers.split(' ') crash on ''.
   A: Both are tested: sort_numbers('') must return '', and inputs with repeated words (for example 'two two three three four five six') must keep every copy in sorted order. Words are always separated by single spaces with no leading or trailing spaces.

15. Q: For median, should the result type matter (e.g. 3.0 for an odd-length int list, or 8 instead of 8.0), and should float elements be tested (compared with a tolerance)?
   A: The result type doesn't matter as long as == holds, so 3.0 for an odd-length int list and 8 for an expected 8.0 both pass; an even-length list must give the true mean, so 2.5 cannot be floored. Float elements are tested (about 150 lists), and float results are accepted within an absolute tolerance of 1e-6. Lists are never empty.

16. Q: For fib, is n = 0 a valid input, and if so must fib(0) be 0?
   A: Yes: fib(0) is tested and must return 0, and fib(False) is tested and must return 0 as well.

17. Q: For vowels_count, should the empty string (expected 0) or strings with non-letters or accented letters be tested? Many solutions index s[-1] and crash on ''.
   A: The empty string is tested and must return 0. Strings with non-letters, spaces or accented or other non-ASCII letters are never tested; every other input is plain ASCII letters in either case, and many end in y or Y.

18. Q: For is_multiply_prime, should tests stay within 1 <= a < 100 as the statement says, or also check a >= 100 (and 0 or negatives)?
   A: Nothing at or above 100 is tested; inputs range from -102 to 99. About 30 inputs are 0 or negative, and all of them must return False.

19. Q: For split_words, when there is no whitespace and the text has empty comma-separated pieces ('a,,b', ',a', 'a,'), should the empty strings stay in the result, be dropped, or should such inputs not be tested?
   A: Not tested: no comma-split input contains empty pieces. For reference, the owner's solution would keep them, like str.split(',').

20. Q: For is_nested, how long may the input be? Strings longer than ~25 characters fail solutions that enumerate all subsequences.
   A: Inputs go up to 469 characters, with many over 300, so enumerating all subsequences FAILS. Each input must finish within max(4 s, 4 x the reference's time), and the reference is a simple quadratic scan.

21. Q: For string_sequence, is a negative n a valid input, and if so what is expected ('' or something else)?
   A: Not tested: n is never negative; tested values range from 0 to about 1,000,000, and string_sequence(0) must return '0'.

22. Q: For max_element, should lists of floats or other comparable types (e.g. strings) be tested, and is the empty list a valid input?
   A: Float lists are tested (about 230 all-float lists and a few mixed int/float lists), and the result must ==-equal the largest element. Strings and other non-numeric elements are never tested, and neither is the empty list.

23. Q: For add, are floats valid inputs despite the int annotation, and should integers beyond 64 bits be tested?
   A: Floats are never passed; all inputs are ints, plus a few bools (for example add(True, True) must return 2). Integers far beyond 64 bits are tested, up to about 10^29, and the sum must be exact.

24. Q: For histogram, should inputs with extra spaces (e.g. 'a  b ', ' a') be tested, with empty tokens ignored?
   A: Yes, heavily: most inputs contain double spaces, and many have leading or trailing spaces, such as ' p r' or 'h  i j j   k l  m  o o  '. Empty tokens must be ignored, and histogram('') must return {}; strings made only of spaces are never tested.

