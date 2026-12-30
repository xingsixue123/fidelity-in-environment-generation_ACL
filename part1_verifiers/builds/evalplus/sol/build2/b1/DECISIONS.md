# Grading decisions

The verifier calls the named function on deterministic boundary cases and pseudorandom cases. All submissions run in a separate `sys.executable -I` process, with standard output and error discarded, an eight-second wall timeout, and a single JSON result sent back to the parent. Any syntax error, missing function, exception, nonfinite numeric output, unsupported output type, malformed response, or timeout fails. The task's supplied `List`, `Tuple`, `Any`, `math`, and `poly` names are available where useful, so a solution that relies on starter code imports or the supplied P032 helper can run. Each call gets its own input objects, and all calls for one verification run in the same subprocess. Exact return types are checked for lists, tuples, strings, booleans, and integers. Numeric output for P002 and P032 may be any finite real number. No network, downloads, or outside task material were used.

| Task | Valid inputs and comparison decision |
| --- | --- |
| P000 | Finite lists of real numbers and real thresholds, including empty lists, duplicates, and nonpositive thresholds. Two *distinct positions* must have absolute difference strictly less than the threshold. Boolean result. Boundary tests use exactly representable fractions. |
| P002 | Positive finite real numbers, including whole numbers. Compare the fractional part `number - floor(number)` with absolute tolerance `1e-12`. |
| P006 | Zero or more nonempty, balanced parenthesis groups separated by spaces, possibly repeated or at the ends. Return a list of each group's maximum nesting depth. The empty input returns `[]`. |
| P009 | Lists of integers, including empty and negative lists. Return the inclusive running maximum at every position; empty returns `[]`. |
| P022 | Lists containing Python integers and ordinary nonintegers (strings, floats, nulls, lists, and dictionaries). Preserve integer order. The bool/subclass ambiguity is left untested. |
| P023 | Any Unicode string, including empty strings, whitespace, and combining characters. Use Python `len`, which counts code points. |
| P032 | Nonempty coefficient lists with odd highest degree and nonzero leading coefficient, as specified by the even coefficient count. The supplied `poly` definition fixes coefficient order. Any finite real zero is accepted if `abs(poly(xs,x)) <= 1e-5 * max(1, sum(abs(xs[i]*x**i)))`; tested roots have magnitude at most five. An arbitrary one of multiple roots is valid. |
| P039 | Positive integer indices 1 through 9. Fibonacci starts `0,1,1,2,...`; a Fibonacci number is included if it is prime. Exact integer result. |
| P052 | Lists of finite numbers and integer thresholds, including empty lists. Every element must be strictly below `t`; empty is vacuously true. |
| P063 | Nonnegative integer indices through 60. The sequence starts `0,0,1` and uses the stated sum of the previous three terms. Exact integer result. |
| P076 | Positive integer `x` and `n`. An exponent is a nonnegative integer, so `1` is a power of every tested base, and a base of `1` yields only `1`. Exact boolean result. The statement does not settle negative or fractional domains, so those are untested. |
| P099 | Ordinary finite decimal strings, including signs, integers, and halves. Use exact decimal interpretation and round the nearest integer, resolving exact ties away from zero. Exact integer result. |
| P102 | Positive finite real `x` and `y`, including integer values and `x > y`. Return the largest even integer in the inclusive real interval, or `-1`. Exact integer result. |
| P112 | Strings `s` and `c`, including empty strings. Delete every character of `s` found anywhere in `c`, preserving case and order. Return exactly a tuple of the result string and its palindrome boolean; empty is a palindrome. |
| P123 | Positive integers, including `1`. Follow Collatz through the first `1`, retain odd terms, and sort them ascending. Return a list of integers. |
| P124 | Any ordinary string. Require exactly `mm-dd-yyyy` with ASCII digits; year is four digits with no numerical year restriction in the statement. February allows days 1 through 29 in every year; the other month limits are exactly as stated. No leap-year rule is added. |
| P126 | Lists of nonnegative integers, including empty lists. Elements must be nondecreasing, and each value may occur at most twice. This follows the explicit examples where two copies are allowed but three are not. |
| P127 | Closed intervals represented by pairs of integers with start <= end. Intersection length is `min(end)-max(start)`, not the number of integer points. Only prime lengths of at least two return `"YES"`; disjoint or point intersections return `"NO"`. |
| P128 | Integer arrays, including empty, zero, and negative values. Empty returns `None`; otherwise multiply the sum of absolute values by the product of signs, where any zero forces zero. Exact integer result. |
| P135 | Arrays of distinct integers, including empty and singleton arrays. Return the largest zero-based index `i` with `arr[i] < arr[i-1]`, or `-1`. |
