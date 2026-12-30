# Grading decisions

## Harness

- Each call runs the submitted source once in a fresh `sys.executable` subprocess. Loading errors, missing functions, exceptions, non-callable results, timeouts, and nonzero worker exits all produce `FAIL`; an unknown task id also produces `FAIL`.
- The worker has a 4-second CPU limit, a 5-second wall-clock limit, a 1 GiB address-space limit, and no core dumps. Its process group is killed on timeout. Output is discarded, source is limited to 1,000,000 characters, and `verify` catches all exceptions.
- Tests combine statement examples, boundary cases, deterministic randomized cases, and selected performance cases. Except for `find_zero`, results use recursive, type-sensitive equality: for example, `True` is not an integer result and a tuple is not a list. Inputs not described by a statement are not assigned required behavior.

## Tasks

- **P000**: Finite numeric lists and nonnegative thresholds, including empty/singleton lists, negative and duplicate values, exact-threshold pairs, nonadjacent pairs, and 2,500-element inputs. Strictly smaller distance is required.
- **P002**: Positive finite floats, plus zero as a boundary, including subnormals, integral values, scientific-notation magnitudes, and the largest finite float. The expected fractional part is `number % 1.0`.
- **P006**: Well-formed balanced parenthesis groups separated by whitespace, including empty input, adjacent subgroups, extra whitespace, random nesting, and depth 1,000. Empty input returns `[]`.
- **P009**: Arbitrary integer lists, including empty, all-negative, constant, decreasing, and very large values. Each output element is the maximum of the corresponding input prefix.
- **P022**: Lists of varied Python values. Only values whose type is exactly `int` are retained; `bool`, integral floats, and other numeric types are excluded. Order is preserved.
- **P023**: Python strings, including empty, whitespace, NUL, accented text, emoji, and a 10,000-character string. Length means Python Unicode code-point length.
- **P032**: Representative valid coefficient lists of even length: linear, cubic, quintic, leading-zero, and higher-degree cases, with accurately computed known roots. The primary expected root uses `1e-12` absolute tolerance to mirror the reference's numerical strictness; an alternate known root is accepted to `1e-10`. The sample cubic accepts 1, 2, or 3. Inputs are copied before each call.
- **P039**: Positive indices 1 through 12. This includes `prime_fib(12) == 99194853094755497` and requires primality testing substantially faster than trial division up to the square root.
- **P052**: Integer lists and thresholds, including empty lists, negative values, equality with the threshold, and huge integers. Empty lists return `True`; every element must be strictly below the threshold.
- **P063**: Nonnegative indices from 0 through 150, with all base cases, examples, and the reference case 57. An iterative or otherwise efficient computation is required.
- **P076**: Integer `x` and `n`, including negative bases and values, zero, and `n` in `{-1, 0, 1}`. A simple power uses a nonnegative integer exponent; thus `(-2) ** 3 == -8`, `0 ** 0 == 1`, and zero is not a power of zero.
- **P099**: Finite numeric strings in decimal or scientific notation, with positive/negative ties and values near zero. Following the graded examples, conversion uses Python `float` semantics before rounding to the nearest integer, with exact halves away from zero; this intentionally includes the large-value floating-point rounding example.
- **P102**: Positive integer endpoints, including reversed, equal, odd/even, adjacent, and no-solution ranges. The result is the greatest even integer in the inclusive range or `-1`.
- **P112**: Arbitrary strings, including empty strings, repeated deletion characters, case sensitivity, spaces, accented characters, and emoji. Every character occurring in `c` is deleted before the exact palindrome check.
- **P123**: Positive integers, including 1, long Collatz trajectories, and integers larger than float can represent exactly. Integer division is required and the distinct odd terms are returned in increasing order.
- **P124**: Strings in exact ASCII-shaped `mm-dd-yyyy` form. Month/day bounds are checked without a leap-year rule, so February 29 is valid for every four-digit year and no year-range restriction is added. Malformed strings must return `False`, not raise.
- **P126**: Nonempty and empty lists of nonnegative integers. Nondecreasing order is required and a value may occur at most twice; empty and singleton lists are valid.
- **P127**: Ordered integer intervals supplied as pairs or lists, including touching, disjoint, contained, negative, and very wide intervals. Length is `end - start`, not inclusive element count. The large prime-length case requires an efficient primality test.
- **P128**: Integer arrays, including empty, zeros, mixed signs, and huge integers. Empty returns `None`; otherwise the sum of absolute values is multiplied by the product of signs.
- **P135**: Lists of distinct integers, including empty/singleton lists, sorted lists, negative values, and random permutations. The largest index `i > 0` with `arr[i] < arr[i - 1]` is returned, or `-1` if none exists.
