# Grading decisions

## Execution and comparison

- Every submission is compiled and executed exactly as supplied, without import injection, markdown extraction, or support for body-only answers. The submission namespace has `__name__ == '__main__'`, so normal main blocks run. Standard input is exhausted, and output and errors are discarded.
- The required name may be bound to any callable; normal Python last-binding-wins behavior applies. A missing function, exception, `RecursionError`, non-finite root, timeout, or signal exit is a failure.
- Each input runs in a fresh fork of the submission process, with a 4.0 second wall-clock limit and no retry. This prevents input mutation and global-state changes in one test from affecting another. Test children and their process groups are killed on timeout. A 30 second parent watchdog is only a final containment safeguard required by the harness.
- Tests run once in a fixed order. No reruns are used for nondeterministic submissions. No memory or process-count rlimit is imposed; subprocess and process-group isolation handles accidental hangs, crashes, and output without adding limits that could reject legitimate large-integer or numpy code. This is not a filesystem security sandbox.
- Scalar results use ordinary Python `==`, including value-equal results of other numeric types. Expected lists and tuples require the exact outer container type and length, with recursive scalar comparison. Empty `prod_signs` requires `None` by identity. Inputs may be mutated.
- Correct reference programs for all 20 tasks pass the suite. Deliberately wrong implementations, syntax errors, missing imports, missing helpers, wrong container types, non-strict comparisons, floating-logarithm solutions, exact-decimal rounding, infinite loops, exponential FibFib, and linear/sqrt-only primality tests were also exercised.

## Per-task tests

### P000 `has_close_elements`

Pairs use ordinary floating-point subtraction and strict `< threshold`. Tests include empty and singleton lists, exact boundaries, duplicates, negative values, nonadjacent pairs, and rounding-sensitive examples. Non-positive thresholds are not tested.

### P002 `truncate_number`

The expected value is `number - int(number)`, with absolute tolerance `1e-6`. Inputs are positive floats, including integer-valued floats, values near 2.9e9, and exponent-notation values down to `5e-324`. The exact input `3.0` is not used.

### P006 `parse_nested_parens`

Tests contain balanced groups separated by single spaces, with varied depths and multiple groups. The empty string must return `[]`. Leading, trailing, and repeated spaces are not tested.

### P009 `rolling_max`

Tests include empty, increasing, decreasing, negative, repeated, and 40-element lists, plus large integers. The result must be a list.

### P022 `filter_integers`

Only values with `type(value) is int` are retained. Booleans, integer-valued floats, nested containers, strings, bytes, complex values, and null values are rejected. Numpy scalars are not supplied.

### P023 `strlen`

Expected lengths are Python code-point lengths. Tests include ASCII, accents, precomposed and combining characters, CJK, Greek, emoji, control characters, and strings up to 300 code points.

### P032 `find_zero`

The submission must define everything it uses; the stub's `poly` is not injected. A result passes when it is a finite real number and `abs(poly(xs, x)) <= 1e-4`, using the stub's `math.pow` evaluation exactly. Any real root is accepted; all-zero polynomials accept any finite real result.

The 22 integer-coefficient cases have even lengths from 2 through 20. They include large and ill-conditioned coefficients, multiple roots, repeated roots, leading listed coefficients of zero, even effective degree, and the all-zero lists `[0, 0]` and eight zeros. The docstring's exact cubic is not included.

### P039 `prime_fib`

All `n` from 1 through 12 are tested. The largest expected result is `99194853094755497`, requiring fast primality testing under the per-input timeout.

### P052 `below_threshold`

Strict element `< t` is required. Tests include equality at the threshold, negative values, floats, large integers, and empty lists with positive, zero, and negative thresholds.

### P063 `fibfib`

Every `n` from 0 through 102 is checked against precomputed arbitrary-precision integers. Iterative and memoized implementations pass; exponential recursion reaches the timeout.

### P076 `is_simple_power`

Tests use exact integer semantics, including zero, one, negative bases and values, odd and even exponents, non-powers adjacent to powers, and values up to approximately `4.7e21`. In particular, `(0,0)` and every `(1,n)` are true. Floating-point logarithms without exact integer verification are rejected.

### P099 `closest_integer`

Inputs are converted with `float()` before computing nearest integer with ties away from zero. Tests include trailing/leading zeros and dots, `-0`, positive and negative ties, long strings, rounding-sensitive strings, and integers beyond `2**53`. Exponents, leading plus signs, and surrounding whitespace are not tested. Exact-decimal implementations fail the large-float cases.

### P102 `choose_num`

Both arguments are positive integers. Tests include inclusive endpoints, odd/even singleton ranges, empty and reversed ranges, values through `1000001`, and ranges approximately 12000 wide.

### P112 `reverse_delete`

Deletion uses case-sensitive character membership, followed by a palindrome check. Tests include empty inputs, complete deletion, repeated characters, accents, and emoji. The exact outer result type must be a tuple; its Boolean component follows scalar `==` rules.

### P123 `get_odd_collatz`

Tests include small sequences, longer sequences, a large power of two, and `10**34 - 1`, whose sequence takes 961 steps. Results must be sorted lists containing each odd sequence value once in sequence-generation semantics (duplicates are not relevant to these terminating sequences). The largest expected list is stored as a compressed literal fixture in `verifier.py`.

### P124 `valid_date`

Validation is strict ASCII `mm-dd-yyyy`: exactly ten characters, fixed hyphens, two month/day digits, and four year digits. Whitespace, newlines, short parts, Unicode digits, and separators other than `-` fail. Month-specific limits are 31/30/29; February 29 is valid in every year and the year value is otherwise unrestricted.

### P126 `is_sorted`

The list must be nondecreasing and no value may occur more than twice. Empty and singleton lists pass. Tests include duplicates, triples, descending and unsorted lists, 40-element lists, and large integers.

### P127 `intersection`

Intervals are passed as two-element lists. Length is `min(end1,end2) - max(start1,start2)`, not inclusive point count. Only lengths of at least 2 that are prime return `YES`. Tests include disjoint/touching intervals, negative endpoints, containment, small primes/composites, and prime/composite lengths around `1.0e9` to `1.1e9`.

### P128 `prod_signs`

The result is the sum of magnitudes times the product of signs (`1`, `-1`, or `0`). Empty input requires exactly `None`. Tests include positive/negative single elements, zeros, odd/even negative counts, and large integers.

### P135 `can_arrange`

The result is the largest index `i` for which `arr[i] < arr[i-1]`, or `-1` if none exists. Empty, singleton, sorted, descending, negative-valued, multi-descent, and 40-element arrays are tested. Inputs contain no duplicate values.
