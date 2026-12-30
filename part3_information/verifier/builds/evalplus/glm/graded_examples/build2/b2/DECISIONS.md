# Grader decisions

## General

- `verifier.py` embeds the tests. Each submission is written to a temporary file and loaded only in a fresh `sys.executable` subprocess; the grader process never loads or executes submission code.
- The subprocess is started in its own session and killed as a process group after 28 seconds. Each individual function call has a 4-second wall-clock timeout, matching the timeout shown by the sample rejections.
- The first failing or hanging call stops grading that submission. Any load error, missing function, exception, wrong output, or timeout is `FAIL`.
- Results are compared with Python equality. Tuple/list distinctions therefore matter, while dictionary ordering does not.
- Valid domains follow each task statement and its worked examples. The grader does not require defensive type checks for invalid domains, except where examples explicitly extend the tested domain (notably negative inputs for P075/P077/P116).

## Per-task test choices

- **P015:** non-negative integers including 0; catches reversed sequence construction.
- **P019:** all ten numerals, duplicates, and multiple spaces; duplicates must be preserved.
- **P028:** empty lists, repeated/empty strings, and Unicode.
- **P035:** negative and floating-point values plus a 33-element list; catches initializing a maximum to 0 and exponential recursive reslicing.
- **P043:** includes the reference grader's empty-string edge case as `False`, plus empty/one-element lists, zero pairs, and repeated opposites; two values at distinct positions summing to zero count.
- **P047:** odd/even-sized inputs, negatives, floats, and one-element lists. The even-length example is expected to average the two central values (8.0 for the second doctest list).
- **P053:** integer addition including zero, negatives, and large integers.
- **P055:** includes `fib(0)=0` and `fib(63)`, so rejecting 0 or exponential recursion fails.
- **P064:** empty words, uppercase vowels, and terminal `y`/`Y`; interior `y` is not counted (so `rhythm` returns 0).
- **P075:** treats “multiplication of 3 prime numbers” as exactly three prime factors counted with multiplicity (so 8, 12, 98, and 99 pass); negatives, 0, 1, primes, and semiprimes fail.
- **P077:** checks both signs, zero, large cubes, and near-cube values; integer-exact cube checking is required.
- **P095:** empty dictionaries fail; all keys must be strings and uniformly lowercase or uppercase. Digit/punctuation keys and mixed case/non-string keys fail.
- **P107:** counts the palindromes themselves by numeric parity, as shown by `(8, 13)` for 123; includes 1 and 1000.
- **P111:** uses whitespace tokenization, requires only maximum-count tokens in the result, and returns `{}` for empty input.
- **P116:** follows the worked reference ordering: `(popcount(x), x)`, including the negative-array example `[-4, -2, -6, -5, -3]`; also checks empty arrays and duplicates.
- **P121:** uses zero-based positions and checks negative odd integers.
- **P125:** whitespace has priority over commas; whitespace splitting collapses runs, comma splitting preserves empty fields, and the no-separator case counts lowercase letters `b,d,f,...`.
- **P131:** a positive integer with no odd digit returns 0; otherwise odd digits are multiplied.
- **P132:** accepts only when there are positions `i<j<k<l` forming `[ [ ] ]`; tests all provided boundary patterns.
- **P160:** evaluates with ordinary Python precedence (`**`, then `*`/`//`, then `+`/`-`), including floor division and exponentiation. It does not test division by zero because the statement gives no defined result for that case.
