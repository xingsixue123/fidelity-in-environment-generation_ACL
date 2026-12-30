# Session a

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


# Session b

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
