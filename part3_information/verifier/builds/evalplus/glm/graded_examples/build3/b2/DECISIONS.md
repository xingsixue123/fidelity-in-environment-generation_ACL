# Grader decisions

## Execution model

- `verifier.py` never evaluates a submission in its own process. Each call launches `runner.py` with `sys.executable` in a new process group.
- The runner compiles and executes the submitted source in an isolated namespace, then invokes the required function directly. A submission that prints or writes to stderr is not penalized; the runner captures both streams.
- A submission gets a 4.0-second limit per test call and an 18.0-second total limit. The runner also has CPU and address-space resource limits. The outer verifier waits at most 25 seconds and terminates the whole process group on timeout.
- Loading errors, missing functions, exceptions, timeouts, oversized submissions, malformed output, unknown task IDs, and invalid argument types all return `FAIL`.
- Comparisons are type-sensitive (`True`, `1`, and `1.0` are not interchangeable unless the task's expected result has that exact type). Dictionary order is ignored.
- Testing stops at the first mismatch, like the supplied rejected examples. If all cases pass, the grader returns `PASS`.

## Test suite

- Deterministic cases are stored in `cases.py` and shared by all submissions for a task.

## Input and output choices

- Tests are deterministic and include the documented edge cases, all supplied failing inputs, empty inputs where the examples establish their behavior, duplicate values, negative values where the examples require them, and randomized values within each task's stated domain.
- Invalid inputs are not generally tested, except where a supplied example explicitly establishes behavior (notably the empty string for `pairs_sum_to_zero`).
- `fib` covers the non-negative convention `fib(0) == 0` and enough large indices to reject exponential recursion.
- `iscube` uses large positive and negative integers, so linear scans or floating-point cube roots without adjustment can fail.
- `sort_array` follows the supplied example for negative integers: Python's `bin(x).count("1")` and numeric value form the sort key.
- `check_dict_case` uses `str.islower()` and `str.isupper()`; punctuation, digits, the empty string, and other caseless keys are not accepted.
- `histogram` splits on runs of whitespace and ignores empty tokens. `split_words` uses the reference convention of detecting a literal space (not tabs or newlines) for its whitespace branch; otherwise it splits on commas, or counts lowercase ASCII letters in odd alphabet positions.
- `do_algebra` inputs avoid division by zero but cover precedence, associativity, floor division, and exponentiation.
- For `is_nested`, the supplied examples are treated as defining a valid contiguous bracket substring containing a nested pair. Random strings are checked against this interpretation; the `[]]]]]]][[[[[]` example is false because it has no such balanced substring.
