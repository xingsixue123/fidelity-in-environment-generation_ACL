# Grading decisions

## Harness

- `verifier.py` loads 299 fixed inputs and expected outputs from `test_data.py`. Each test runs in a fresh `sys.executable -I` subprocess; no submission is executed in the parent process.
- The source is compiled exactly as submitted. There is no Markdown extraction, body-only completion, import injection, or helper injection. The required name is looked up after execution and may be any callable, so aliases work and the last binding wins.
- The submission namespace has `__name__ == "__main__"`, so guarded module-level code runs. Missing names, syntax errors, exceptions, missing functions, and `RecursionError` all fail.
- Each input has a 4-second in-process alarm, plus a 5-second parent watchdog that also covers interpreter startup and kills the subprocess process group. Reference calls are all milliseconds, so this is `max(4 s, 4 * reference time)` rounded to the effective 4-second budget. There is no retry.
- Standard output and error are discarded, submissions run in a fresh temporary working directory, and the hash seed is fixed. Tests run once, in a fixed order, stopping at the first failure. Nondeterministic submissions are not rerun.
- This isolates crashes, loops, prints, and accidental filesystem interactions. It is not a security sandbox for deliberately malicious code: there are no memory, process-count, network, or filesystem-access limits beyond process isolation and the watchdog.
- Scalars use ordinary Python `==`; numeric values of another scalar type therefore pass. Lists and tuples require the exact container type, with recursive element comparison. Expected `None` requires `actual is None`.

## Tasks

- **P000:** Empty, singleton, duplicate, unsorted, negative, and 40-element inputs. Tests include strict exact-boundary pairs and the specified binary-float rounding cases. A pair passes only when `abs(a-b) < threshold`.
- **P002:** Positive integer-valued, ordinary, large (about `2.9e9`), and exponent-notation floats down to `5e-324`. The expected value is `number - int(number)`, with absolute error at most `1e-6`.
- **P006:** The empty string must produce `[]`; other inputs are balanced groups separated by single spaces, including depth 100. The exact list type and depths are checked.
- **P009:** Empty, singleton, decreasing, negative, repeated, large-integer, and 40-element inputs. The exact list type is required; scalar elements use `==`.
- **P022:** Only `type(x) is int` survives. Tests include booleans, integer-valued floats, `None`, bytes, containers, and very large integers; nested integers are not extracted.
- **P023:** Empty, ASCII, accented, emoji, combining-character, control-character, and 300-character strings. Length is Python code-point `len`, not UTF-8 bytes.
- **P032:** Twenty-two integer-coefficient lists of even lengths 2–20, with coefficients bounded by `1.9e9`. They include large and ill-conditioned coefficients, repeated and multiple real roots, trailing zero coefficients, and two all-zero lists. A finite real result passes when the stub's `poly` residual is at most `1e-4`; any root is accepted, and any finite real result passes an all-zero polynomial. No `poly` helper is supplied.
- **P039:** Every `n` from 1 through 12, including the exact result `99194853094755497`. The 4-second limit requires fast primality testing.
- **P052:** Empty lists at thresholds 5, 0, and -1, equality at the threshold, negative values, floats, and longer lists. Comparison is strict `<`; an empty list returns true.
- **P063:** Base cases, small values, and selected values through `n=102`, including both 101 and 102. Exact integer results are required; exponential recursion times out while memoized recursion fits.
- **P076:** Zero, one, negative bases and values, `(0,0)`, `(16,-2)`, `(-2,-2)`, and exact large powers through about `4.7e21`, plus near misses. Expected outputs use exact integer exponentiation semantics, not logarithms.
- **P099:** Ties round away from zero after conversion with `float()`. Tests include trailing/leading zeros and dots, leading dots, `-0`, float-rounding-boundary strings, values beyond `2**53`, and 308-digit strings. Exact decimal arithmetic therefore fails the specified large-value cases.
- **P102:** Inclusive even/odd endpoints, singleton and reversed ranges, widths up to 12,000, and values around 1,000,001. Inputs are positive integers.
- **P112:** Empty inputs, complete deletion, palindromes, repeated deletion characters, accented text, and emoji. The return must be a tuple `(string, boolean-valued scalar)`; a list fails.
- **P123:** Values from 1 through about `1e34`, including `261030408192`, whose Collatz path has 961 steps. The exact sorted list type is required; input mutation is irrelevant.
- **P124:** Strict ASCII `mm-dd-yyyy`: exactly ten characters, two-digit month/day, four-digit year, and hyphens in fixed positions. Tests reject whitespace, newlines, short/long years, Unicode digits, and malformed separators. February 29 is valid in every year; the numeric year is otherwise unrestricted.
- **P126:** Empty/singleton lists, sorted and unsorted lists, duplicates at different positions, and two versus three copies. Ascending means nondecreasing, but any value occurring more than twice fails.
- **P127:** Inputs are two-element lists. Intersection length is `max(0, min(end)-max(start))`, without adding one. Tests cover empty/zero/one-length intersections, negatives, and prime/composite lengths through `1100000009`.
- **P128:** Empty, singleton, mixed-sign, zero-containing, large, and 40-element arrays. Empty returns exactly `None`; nonempty results use scalar `==`.
- **P135:** Empty/singleton, increasing, decreasing, multiple inversions, negative values, and 40-element arrays. The largest index `i` with `arr[i] < arr[i-1]` is returned, or -1.

Input mutation is allowed because every case is fresh and only its return value is checked. All test expectations are precomputed independently of submissions.
