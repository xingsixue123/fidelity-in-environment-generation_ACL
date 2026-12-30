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


Your input directory: `<data>/spec_a` (read-only). Your working directory: `<data>/build`.


## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Problem 23: how many test strings per file, with what length distribution (how many near L=1000), which special cases (t longer than s, t=s, periodic near-misses), and what share with answer 1?
   A: Each file's strings are regenerated deterministically from its Tid (Tid mod 100 picks the family, Tid div 100 seeds the randomness), one family per file: four hand-picked pairs; 100 random pairs with |s|=10 and t a slice of s that is mutated 60% of the time; 100 suffix pairs and 100 prefix pairs of a random 10-letter string (t is often equal to or longer than s); the periodic near-misses c^99a vs c^9b and c^9a; c^599a vs c^99b plus a random 500-letter s with its 250-letter middle slice; and ten consecutive blocks (about 119,000 strings each) of all ordered pairs of a/b/c strings of lengths 1-6. No string is near L=1000: the longest are 751, 701, 111 and 101, and every other string has L <= 21. The answer is 1 for about half the strings in the small families (2 of 4, roughly 50-60% of each 100-string set, 1 of 2 in each long-string pair) but only about 0.6-1.5% in the exhaustive blocks, where t is usually longer than s.

2. Q: Problem 23: if the program fails one generated string (wrong output, too many steps, or string too long), does the whole test file get 0, or only that string?
   A: The whole test file gets 0 if any one generated string fails, whether by wrong output, exceeding 2*max(2L^2,50) executions, or the string growing beyond 2*(2L+10). Per-string scores are averaged only when every string in the file passes.

3. Q: Problem 112: how strong should the 60-point reference R be: a careful offline optimisation (good answers get about 60, weaker ones proportionally less), or a simple baseline construction (most decent answers land just above 60)?
   A: Use the stored per-test reference distance exactly as given (about 0.1052 for n=1000, rising to 0.3109 for n=123). It comes from a moderately relaxed placement: clearly stronger than a naive spiral, but ordinary repulsion optimisation beats it. Well-optimised answers therefore land only slightly above 60, and weaker ones get 60*X/R.

4. Q: Problem 210: red bases with defense d=0 (about 10% of total value in tests 2 and 3): are they destroyed from the start (free points, even for empty output), destroyed only by an attack of at least 1 missile, or by an attack with count 0?
   A: A red base with defense 0 counts as already destroyed from the start: fighters may enter its cell, and any attack on it is ignored. It never adds its value to V, even with empty output, but its value still counts in W.

5. Q: Problem 23: should blank lines and surrounding spaces in the submitted A=B program be ignored, or make the program invalid?
   A: Neither is allowed: every line read, including a blank line or an extra empty line at the end, must be a valid instruction made only of the allowed characters, so a blank line or any space makes the program invalid (0). Only a single terminating newline after the last instruction (and CRLF line endings) is tolerated.

6. Q: Problem 145: if a contestant prints the grid with trailing spaces stripped (lines shorter than 12), is the output invalid (0), as 'trailing spaces are significant' suggests, or should short lines be padded? Are '\r' line endings and trailing empty lines tolerated?
   A: Each of the 12 rows must be exactly 12 characters after any characters other than spaces and the digits 0-3 are stripped from its ends. Rows with stripped trailing spaces (or an all-blank row printed empty) are invalid (0) and are not padded. A trailing '\r' on a line is tolerated, as are empty lines after the 12th row.

7. Q: Problem 210: within a frame, are commands applied one by one in output order (so a fighter can move, then refuel or attack in the same frame)? May a fighter refuel or reload only when 'landed' (it did not move that frame)? Can a fighter move more than once per frame?
   A: Commands take effect immediately, one by one in output order, so in the same frame a fighter can move and then refuel, reload or attack (or do them in the other order). Refuelling and reloading only require the fighter to be on a blue base at that moment, with no 'landed' condition. Each fighter makes at most one successful move per frame: later move commands for it in that frame are ignored, while a failed move does not use up its move.

8. Q: Problem 210: if a fuel/missile request exceeds the base supply or the fighter's free capacity, is it partly fulfilled (clamped) or ignored entirely? Is an attack with more missiles than carried ignored?
   A: Nothing is clamped: a fuel or missile request larger than the base's remaining supply or the fighter's free capacity is ignored entirely, with nothing transferred, as is any count <= 0. An attack with more missiles than the fighter carries is likewise ignored and consumes nothing.

9. Q: For the token-based problems (6, 15, 22, 112, 213, 225): should extra non-whitespace output after a complete answer make it invalid (0 points), or be ignored? And may any whitespace act as a separator, or must line breaks match the stated format?
   A: On all of these problems, any non-whitespace output after a complete answer makes the output invalid (0 points). Within the answer, any whitespace (spaces, tabs, newlines, in any amount) separates tokens, and line breaks need not follow the stated layout.

10. Q: Problem 6: must the output contain the Q line (row lengths) as in the sample grader format, or should 'K followed by the K x K grid' also be accepted? Is the blank third line required?
   A: After K, the output must contain the row-length line, i.e. K values each equal to K, followed by the K x K grid; an output of 'K then the grid' is rejected. Whitespace is free, so the blank third line is not required, and the scenario count must not be printed.

11. Q: Problem 210: are commands after the 15000th 'OK' simply ignored, and are commands after the last 'OK' (an unclosed frame) executed or dropped?
   A: At most 15000 frames are read, and any non-whitespace content after the 15000th OK makes the output invalid (0) rather than being ignored. Commands after the last OK (an unclosed final frame within the limit) are executed as part of that frame.

12. Q: If an output is too large for the checker to read in time (mainly problem 210's command stream), should it get 0, or be scored on the part that was read?
   A: Not settled by the owner; use your judgment.

13. Q: Problem 11: should trailing spaces, '\r' or trailing blank lines after the move string be tolerated (the statement says not to print them), and is lowercase 'lrud' accepted?
   A: The move string is the first line as printed: CRLF line endings and blank lines after it are tolerated, but trailing spaces on that line become part of the sequence and break the palindrome (0). Lowercase letters are not moves: any character other than L, R, U, D is a no-op step that still counts toward the length, so 'lrud' will in practice fail the visiting or exit check.

14. Q: Problem 22: may a bag be empty (size 0), and should a bag listing the same intersection twice be rejected or deduplicated?
   A: A bag may be empty (size 0). Repeated elements in a bag are deduplicated rather than rejected, and only a bag with more than 4 distinct elements is invalid.

15. Q: Should reference values be hard-coded in the checkers (robust to missing or altered ref files), or read only from the per-case ref files?
   A: Only the sphere-placement problem uses a stored number: its R is the first value of that test's stored reference output and must be read from there, and a missing or non-positive value is a grader failure, not a contestant zero. Every other reference (2n+1, 3N, 1.5N, 23n, 880000, 0.6W with W summed from the input, 44.8, 12*b*max(n,m), max(2L^2,50)) is computed from the test input and fixed constants, independently of any reference file.

16. Q: Problem 112: should X be the claimed min_dist (as the statement says) or the recomputed actual one (they may differ by up to 1e-6)?
   A: X is the claimed min_dist, provided it matches the recomputed actual minimum distance within the 1e-6 tolerance; otherwise the output is invalid.

