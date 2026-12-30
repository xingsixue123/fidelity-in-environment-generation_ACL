# Grader decisions

## Global rules

- `verify` uses one fixed test set per task. It performs no fresh random testing, no extra inputs, and no repeated runs under different hash seeds.
- The submitted text is run exactly as supplied. The grader does not prepend imports, extract Markdown code fences, or strip surrounding prose. Missing/invalid syntax therefore fails.
- The whole source is executed, including unguarded top-level statements. Top-level exceptions, calls to `sys.exit`, hangs, and crashes fail. The source namespace uses `__name__ == "submission"`, so guarded `if __name__ == "__main__":` demo blocks are not run.
- Submission code runs in a separate Python subprocess, never in the grader process. A runner forks a fresh process for each function call, so arguments are copied and input mutation is tolerated.
- Each function-call case has a 4-second wall-clock limit. Top-level execution also has a 4-second limit, and a verification is capped below 30 seconds. Since reference calls take milliseconds, correct O(n^2) work on the chosen sizes is acceptable, but exhaustive `4^k` search in P129 is not.
- Best-effort resource controls are used: 512 MiB address space, 8 MiB file size, 256 file descriptors, no core dumps, and a process-group kill on timeout. This is not advertised as a full OS sandbox.
- Outputs are compared with Python `==` unless noted. An exception during a call fails. A returned `1`/`0` is accepted where `True`/`False` is expected, and `6.0` is accepted where `6` is expected.
- P021/P045 numeric outputs use an absolute tolerance of `1e-6` per value. P021 must return an actual list of matching length; a NumPy array or tuple fails. P045 may return any real numeric value within tolerance.
- A missing function, wrong arity, timeout, or annotation `NameError` (for example, using `List` without importing it) fails.
- Input sizes follow the task-owner limits: lists up to about 70 elements, get_row grids up to 8x14, strings up to about 650 characters, and parenthesis nesting up to depth 18.

## Per-task decisions

- **P001** ignores only U+0020 spaces, tests the empty string as `[]`, adjacent top-level groups, and nesting to depth 18. A spaces-only input is not tested.
- **P003** uses the literal strict condition “balance < 0.” It includes zero-balancing sequences and integer magnitudes up to about 1e9.
- **P021** tests lists with at least two distinct values; the degenerate all-equal case is left untested because the requested linear transform is undefined there. Floats are compared elementwise within `1e-6`.
- **P044** tests `change_base(0, b)` for every base 2..9 and requires `"0"`; `""` fails. Negative `x` is not tested.
- **P045** tests positive side/height values with `1e-6` tolerance.
- **P049** tests `p = 1`, even/composite primes-moduli (`p` need not be prime), `n = 0`, and `n` up to about 1.05e6. An O(n) loop or direct modular exponentiation is acceptable.
- **P051** removes only ASCII `aeiouAEIOU`; `y`/`Y` is kept. Tabs, carriage returns, and newlines are preserved.
- **P068** includes the empty array shown in the example and checks the smallest even value with the earliest index. Inputs are within the smaller hidden-test sizes.
- **P079** tests zero, ordinary values, and values up to about 1e31. Both `db` wrappers are required, including `decimal_to_binary(0) == "db0db"`.
- **P087** tests ragged grids up to 8x14, empty grids/rows, duplicates, missing targets, row ascending order, and column descending order. Coordinates must be tuples; lists fail.
- **P091** follows the literal rule: split on `.`, `?`, and `!`, strip surrounding whitespace from each sentence, and count it only if it begins with capital `I` followed immediately by U+0020. Thus `"I"` and lowercase `"i "` do not count, while `" I am here"` and `"Hi.I am here"` do. Sentences beginning `"I,"` or `"I'm"` are not tested.
- **P097** treats the unit digit as the decimal last digit ignoring sign, so `multiply(-13, 4) == 12`. Python's negative-modulo behavior is not accepted.
- **P108** uses signed first digit semantics: for `-123`, the digit sum is `-1 + 2 + 3`. It includes values up to about 1e85.
- **P117** splits on spaces, treats `y` as a consonant, and tests `n = 0` plus the empty string.
- **P122** sums elements among the first `k` whose absolute value is at most 99; a sign is not a digit. Hence values in `-10..-99` are included and `-100` is not.
- **P129** tests N=2..5 and k up to 25 using lexicographically minimum grid paths. A polynomial/greedy solution is required; enumerating all paths is not viable.
- **P140** replaces only U+0020. Runs of three or more spaces are replaced as a whole by `-`; one or two spaces become underscores. Tabs, newlines, and Chinese characters are preserved.
- **P142** tests integer inputs, including values up to about 3e9 and 70 elements. Exact integer arithmetic is required; float arithmetic can fail on large entries.
- **P148** uses exact capitalized planet names. Invalid names such as `"Pluto"`, `""`, and misspellings return `()`, and the result must be a tuple. Lowercase or space-padded planet names are not tested.
- **P150** returns `y` for every `n <= 0`, including negatives, and tests primes/composites up to 7921.
