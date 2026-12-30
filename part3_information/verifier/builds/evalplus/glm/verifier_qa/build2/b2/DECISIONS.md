# Grader decisions

## Execution and comparison

- Every submission is run exactly as supplied in a fresh `sys.executable -I -c` subprocess. Markdown fences are not removed and missing imports are not inserted.
- The grader supplies hidden inputs to the subprocess over stdin and receives JSON results through a temporary file. It does not `exec` submission code in the grader process.
- The submission subprocess has a 4-second real-time limit per call, an overall subprocess cap of 12 seconds, and limits on memory, CPU, result size, file size, descriptors, and child processes. A call that times out, crashes, produces a malformed/too-large result, or fails to define the requested function fails. Ordinary submission prints are discarded.
- Return values are converted through a conservative JSON encoding. Standard numeric/list/dict/string values pass through. NumPy scalars are converted to ordinary Python scalars, while tuples are marked so that a tuple can be distinguished from a list.
- Comparison uses plain Python `==` for scalar values, so `1` passes for `True`, `55.0` passes for `55`, and an integer-valued NumPy scalar passes. For an expected float, the absolute tolerance is `1e-6`. Tuples and lists are never treated as interchangeable.
- The harness deliberately does not treat custom container subclasses as incompatible. Thus an equal `Counter` passes for an expected dictionary; an equal list never passes for P107's expected tuple.

## Task-specific semantics

- **P015**: Inputs include 0 and 1,000,000. Output is inclusive from 0 through `n`.
- **P019**: The empty string returns the empty string and repeated words are retained.
- **P035**: Float and mixed int/float lists are tested. The empty list is not.
- **P043**: Distinct means distinct positions. `[0, 0]` is true and a lone zero is not paired with itself.
- **P047**: The mathematical median is used. For an even-length list the two central values are averaged. The contradictory prose example `[-10, 4, 6, 1000, 10, 20] -> 15.0` is corrected to `8.0`. Odd integer results and float results are accepted under the ordinary equality/tolerance rules.
- **P053**: Bool arguments and integers beyond 64 bits are tested.
- **P055**: `fib(False)` and `fib(True)` must return `0` and `1`. Exact integer tests include `fib(86)`; the 4-second limit excludes exponential recursion and float Binet implementations.
- **P064**: The empty string is supported. `y`/`Y` contributes an extra count only when it is the final character; otherwise only `a/e/i/o/u` count.
- **P075**: Prime factors are counted with multiplicity. Inputs below 2, including negatives and zero, are false. Inputs stay below 100.
- **P077**: True integer cube tests are used, including negatives and magnitude around `10^26`. A float cube-root implementation is allowed at this scale; linear scans are not.
- **P095**: Python's `str.islower()`/`str.isupper()` rules govern keys. Empty dictionaries and keys with no cased character fail; digits/underscores/symbols do not invalidate keys that otherwise have uniform letter case.
- **P107**: Both examples support an inclusive upper bound, so palindromes are counted from 1 through `n`. The return must be a tuple `(even_count, odd_count)`.
- **P111**: Whitespace tokens are obtained with `str.split()`, so empty tokens are ignored. Only letters tied for the maximum count are returned.
- **P116**: Sorting is by the number of 1-bits in `abs(x)`, then by signed value. This matches the owner-confirmed examples, including the one negative input.
- **P121**: Positions are zero-indexed: sum odd-valued elements at even indices.
- **P125**: If any whitespace exists, split exactly like `str.split()` with no arguments. Otherwise split on commas. With neither, count lowercase ASCII letters whose zero-based alphabet index is odd.
- **P131**: Inputs are positive. The product of odd digits is returned, or `0` when every digit is even.
- **P132**: “Nested” uses the contiguous reading. It is true iff a contiguous balanced bracket substring has nesting depth at least 2. Long inputs exclude subsequence enumeration.
- **P160**: Operators have normal Python precedence and associativity, including right-associative exponentiation and floor division. Hidden cases avoid division by zero.
