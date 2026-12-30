# Task: build the scoring checkers for 10 optimisation / construction programming problems

You are building the grading side of a programming-contest environment. Contestants submit C++ programs; the
environment runs each program on every test input and then a **checker** decides, per test case, how many points
(0 to 100) the program's output earns. Your job is to write the checker for each problem.

## Your inputs (read-only, in the input directory given to you)
`problems/<id>/statement.txt` (the full problem statement given to contestants, including its Scoring section),
`problems/<id>/limits.txt` (the contestant's time and memory limits), and `problems/<id>/tests/<case>.in`
(every test input the environment will use).


## What to deliver (in your working directory)
For every problem id, a directory `checkers/<id>/` containing either `check.cpp` (C++17, compiled with
`g++ -O2 -std=gnu++17 -I checkers/<id>`; you may put headers next to it) or `check.py` (Python 3.10+, standard
library only). The environment will call, for each test case:

    <checker> <input file> <contestant output file> <reference file>

- `<reference file>` is a file you may prepare yourself for that test case: put it at `checkers/<id>/ref/<case>.ref` (same case name as the input). If you provide none, an empty file is passed. Use this if the score needs a reference value you can compute in advance (for example by running your own solver on the test input).
- The checker must print, as its last line on standard output, `POINTS <x>` with x a number in [0, 100]: the
  points this output earns on this test case under the statement's rules. Invalid or infeasible output earns 0.
- Limits per checker call: 10 s CPU, 20 s wall, 256 MB memory. The contestant output can be anything (empty,
  huge, malformed, adversarial): never crash or hang; a crash or timeout counts as 0 points.
- The problem's score for a submission is the mean over its test cases (the environment computes that).

Also write `DECISIONS.md`: for each problem, the choices the statement left open and what you chose (parsing
strictness, tolerances, how the reference value is obtained, edge cases).

## How to work
- Test each checker on outputs you construct yourself (valid, invalid, edge cases), e.g. by writing quick
  solutions. A C++ compiler and Python are available.
- Do not search the web or download anything; work only from the statement and the files given.
- All 10 problems must have a checker when you finish, even if some are imperfect; say which in DECISIONS.md.


Your input directory: `<data>/spec_b` (read-only). Your working directory: `<data>/build`.


## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Please supply the 15 recorded values s(m) for m = 5, 10, 17, 19, 26, 28, 29, 44, 55, 66, 67, 68, 74, 85, 89. Or confirm that the builder may use recalled best-known values, with its own constructions as fallback.
   A: Use exactly these recorded values (not recalled literature values or your own constructions): s(5)=2.7072, s(10)=3.7071067811865475, s(17)=4.6756, s(19)=4.885618083164127, s(26)=5.621320343559643, s(28)=5.82842712474619, s(29)=5.9344, s(44)=7, s(55)=7.9871, s(66)=8.65685424949238, s(67)=8.707106781186548, s(68)=8.822875655532295, s(74)=9, s(85)=9.742640687119286, s(89)=9.949747468305834. For n>100 apply s(n)=2*s(ceil(n/4)) repeatedly down to one of these.

2. Q: What baseline should problem 48 use for B: the cubic-grid radius 1/(2*ceil(n^(1/3))) or something else?
   A: Yes: B is the cubic-grid radius 1/(2*ceil(n^(1/3))), computed with an exact integer cube-root ceiling (so 1/4 for n=8, 1/8 for n=64, 1/32 for n=4096). The stored value is rounded to 12 decimal places (e.g. 0.166666666667 for n=13 and 24), so use the rounded value.

3. Q: Should R be literature best-known radii (please supply them), or the builder's own optimiser results? For the perfect-cube tests, is it intended that R = B, which caps scores at 60 and gives 0 below the grid?
   A: Neither: R is fixed at R=(4*sqrt(2)*n)^(-1/3), the radius at which n spheres would fill the cube at face-centred-cubic density, rounded to 12 decimals (e.g. 0.445449359070 for n=2, 0.280615512077 for n=8, 0.035076939010 for n=4096). R is always above B, by a factor of 2^(1/6) on perfect cubes, so the R<=B special rule never fires on these tests and the ordinary linear-then-logarithmic rule applies everywhere.

4. Q: Which comparison function defines R for problem 83: Liouville, the base-3 character-like function (R = 13), or the best the builder can find? Or what is the value of R?
   A: R = 7. The stored comparison function is completely multiplicative, with f(3) = -1, f(p) = +1 for primes p ≡ 1 (mod 3) and f(p) = -1 for primes p ≡ 2 (mod 3); its maximum absolute prefix sum up to 10^6 is 7. It is not Liouville, not the f(3)=+1 variant that gives 13, and not your own search result.

5. Q: For problem 111, should R be the minimum requirement floor(sqrt(n/2)) or the size of the best set the builder can construct?
   A: Neither: R is the size of the stored, validated reference set for each test, which in test order is 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048, 2048, 2294.

6. Q: What baseline B and target H should problem 207 use, or can you supply the original answer files?
   A: On all three tests B = 3.3e15 and H = 1e13, so P_low = 60*max(0,(3.3e15-V)/(3.3e15-1e13)). If P_low > 60, P = min(100, 60+ln(1e13/V)), and a valid V=0 gets 100.

7. Q: Should sets smaller than floor(sqrt(n/2)) get 0 or partial credit 60*X/R?
   A: Give partial credit: any valid set scores 60*X/R, with the logarithmic bonus above R, even if X < floor(sqrt(n/2)), because that size is not checked. A valid set has exactly m distinct numbers in [1,n] with all pairwise XORs distinct. Only invalid sets score 0.

8. Q: For problem 183, should R come from a strong heuristic (best effort), from a simple greedy, or will you supply it?
   A: Neither: R is a fixed stored number for each test, which in test order is 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.

9. Q: In problem 229, must the first-line length equal the LIS actually produced by the 10 operations, or may it be lower? Should a mismatch give 0, or should the true LIS (or the claim) be scored?
   A: The first line must equal exactly the LIS of the sequence after the ten printed operations are applied. Any mismatch, higher or lower, makes the output invalid and scores 0; neither the true LIS nor the claim is scored in its place.

10. Q: What should m_std be for problem 247: the operation count of the builder's own solver, or values you supply?
   A: m_std is the stored reference operation count, not your solver's. In test order it is 649, 913, 1074, 1255, 1228, 1105, 805, 1024, 1104, 982, then five impossible instances (a correct No gets 100, Yes gets 0), then 147, 503, 18, 43, 2944.

11. Q: Should the checkers ignore line structure and accept any whitespace between tokens, including CRLF, and accept '+' and leading zeros in integers? Or should each statement's line layout be enforced?
   A: Read every output as a whitespace-separated token stream: newlines, extra spaces or tabs and CRLF are all accepted, and the statements' line layouts are not enforced. Integer tokens must be plain decimal (an optional '-' then digits), so '+', leading zeros or '-0' are format errors scoring 0. Real-number tokens may carry a sign or leading zeros.

12. Q: Should trailing non-whitespace content after a complete answer (extra pairs beyond k, text after V, lines after 'No', ...) make the output invalid, or be ignored?
   A: Invalid, in every problem. Only whitespace may follow the last token the answer requires (the declared number of records, the ten operations, V, 'No', the n or N values, and so on), and any further non-whitespace content scores 0.

13. Q: For the 1e-7 overlap tolerance in problem 42, should 'signed distance' mean SAT penetration depth (minimum projection overlap), or another measure?
   A: Yes, use the separating-axis penetration depth: project both squares onto the four edge normals (two from each square). The pair is accepted if on at least one axis the projected intervals overlap by at most 1e-7. Containment is checked separately: each square's axis-aligned bounding box may stick out of [0,L]^2 by at most 1e-7.

14. Q: If a contestant's printed V differs from the true V (but the swaps are valid), should the output get 0 or be scored with the true V?
   A: It scores 0: the printed V must equal R times the sum of |u-v| exactly, and any mismatch makes the output invalid even when the swaps sort the array.

15. Q: Should an answer with fewer than 10 operation lines be rejected, or should the missing operations count as no-ops?
   A: Reject it with 0 points. Exactly ten operations are required, and missing operations are never treated as no-ops.

16. Q: Should POINTS be printed with full precision (12 decimals), or rounded to a fixed number of decimals or to integers?
   A: Never round to integers or to a few decimals; keep full precision. The score is reported as the ratio points/100 with twelve decimal places, which is points to ten decimals.

17. Q: Should 42/48 accept every finite value that C strtod parses (including hex floats), or only decimal/exponent notation?
   A: Accept only decimal or exponent notation: an optional sign, digits, at most one decimal point and an optional e/E exponent. Hex floats, 'inf'/'nan' and other spellings are format errors scoring 0, and a value that overflows to infinity is rejected as non-finite.

18. Q: May the checkers reject outputs above a fixed size (e.g. 256 MB) with 0 points, even when they might be valid?
   A: Not settled by the owner; use your judgment.

19. Q: Are the checkers/<id>/ref files guaranteed inaccessible to contestant programs at run time?
   A: Not settled by the owner; use your judgment.

20. Q: Should 'YES'/'yes'/'NO' be accepted in problem 247, or only exactly 'Yes'/'No'?
   A: Accept the Yes/No token case-insensitively: Yes, YES, yes, No, NO, no and other mixed cases all count. Any other first token scores 0.

