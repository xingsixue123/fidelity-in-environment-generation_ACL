# Grading decisions

## Execution and comparison

Each call to `verify` starts one isolated `sys.executable -I -B` subprocess. The submission is compiled and executed only there, with its standard output and error discarded. Loading and each function call have a 4-second deadline; the whole subprocess has a 12-second deadline and is killed as a process group on timeout. Syntax errors, import errors, missing functions, exceptions, timeouts, malformed protocol output, and unknown task ids all return `FAIL`.

Tests include the statement examples, the graded-example boundary cases, deterministic generated cases, and targeted large cases for asymptotic behavior. Inputs are recreated independently for every call. Results are compared by structure and type, including tuple versus list, dictionary keys, booleans versus integers, and integer versus float. No tolerance is needed for the tested arithmetic.

The stated input domains are used rather than testing arbitrary malformed values. The few extensions and statement conflicts are noted below.

## Per-task decisions

- **P015**: Test nonnegative integers from 0 through 30, plus 50 and 100. Negative `n` is outside the intended counting domain.
- **P019**: Test the empty string and space-delimited words from exactly `zero` through `nine`, including duplicates, all values, and long inputs. Empty input returns an empty string.
- **P028**: Test lists of strings, including empty lists and strings, Unicode, whitespace, and multi-character elements. Concatenation preserves order and content.
- **P035**: Test nonempty numeric lists, including all-negative lists, duplicates, and huge integers. The supplied 34-element input is a performance test against repeated recursive maximum computation.
- **P043**: Use distinct list positions, so `[0, 0]` is true while `[0]` is false. Following the graded example, empty string is also accepted as an empty sequence and returns false. Other cases are integer lists.
- **P047**: Test nonempty numeric lists of both parities. The sorted example `[-10, 4, 6, 1000, 10, 20]` has median **8.0**; this follows the graded failing result rather than the erroneous `15.0` in its docstring. Odd-length medians retain the middle element; even-length medians use division by two.
- **P053**: Test signed and zero integers of widely varying magnitudes.
- **P055**: Define `fib(0) == 0` and `fib(1) == 1`, as shown by the graded examples. Test through 80 and at 100, 200, and 500; the 63 case rejects naive exponential recursion.
- **P064**: Accept empty strings. Match ASCII vowels case-insensitively and add one for a final `y` or `Y`; nonfinal `y` does not count. Exhaustively test short strings over a representative alphabet.
- **P075**: Prime factors are counted with multiplicity, so 8, 12, and 30 qualify but 16 and 60 do not. Exhaustively test integers from -150 through 99; nonpositive values are false.
- **P077**: Test negative and positive cubes, neighbors of cubes, zero, and very large integers. Exact integer arithmetic is required, with large noncubes serving as performance tests.
- **P095**: Use `str.islower()` and `str.isupper()` semantics. Every key must be a string, empty dictionaries are false, and punctuation/digit-only or empty keys are false. Strings containing cased letters plus digits can qualify.
- **P107**: Exhaustively test every allowed `n` from 1 through 1000. Palindromes include `n`, and parity concerns the integer itself rather than its number of digits.
- **P111**: Test empty and whitespace-only input, ties, repeated letters, and longer inputs. Splitting uses ordinary whitespace semantics and only maximally frequent letters are returned.
- **P116**: Sort by `(bin(x).count('1'), x)`. This reproduces the reference's negative-number result `[-4, -2, -6, -5, -3]` and its positive result `[1, 2, 4, 3, 5]`, despite contradictory displays in the docstring. Test empty arrays, duplicates, mixed signs, and large integers.
- **P121**: Interpret even positions as zero-based indices 0, 2, 4, etc., as required by the examples. Test nonempty signed integer lists and sum odd values at those indices.
- **P125**: ASCII space is the whitespace delimiter in the reference behavior; runs of spaces are collapsed by `split()`. Only when there is no space are commas used, preserving empty comma-separated fields. Otherwise count lowercase letters whose zero-based alphabet position is odd. Tests use ASCII words and punctuation.
- **P131**: Test positive integers, including every integer from 1 through 500 and large values. Return zero when no odd digit occurs; zero digits do not otherwise alter the product.
- **P132**: Require a balanced bracket run containing actual depth-two nesting. Unmatched closing brackets reset the current run, and unmatched trailing opens do not invalidate an earlier qualifying run. Thus `[[]][[` is true, while `[][][]`, `[[`, and the supplied malformed false example are false. Tests focus on these bracket-stack semantics rather than treating arbitrary `[[]]` character subsequences as sufficient.
- **P160**: Use normal Python precedence and associativity: exponentiation, then multiplication/floor division, then addition/subtraction; exponentiation chains associate right to left. Test the supplied 37 case, floor division, zero operands, and mixed expressions. Generated divisions have nonzero divisors; expressions whose evaluation is undefined are excluded.
