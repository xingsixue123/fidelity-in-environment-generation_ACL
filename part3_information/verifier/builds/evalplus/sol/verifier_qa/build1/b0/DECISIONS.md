# Grader decisions

`verify(task_id, code)` uses the same fixed cases on every call. The cases are explicit boundaries plus values generated with a fixed seed in `verifier.py`; there are no other inputs or fresh random draws. Expected results are computed by the independent `_reference` function in the grader. Only the return value is compared. Mutating input arguments is allowed. A program is run exactly as submitted: no imports or Markdown extraction are added. Its top-level statements execute once in a child process; the namespace is named `__submission__`, so a `__main__` demo block does not execute. All calls for a submission share that child process. Missing functions, exceptions, syntax errors, and timeouts fail.

The child is started with `sys.executable -I` in a temporary working directory. Each call, and top-level execution, has a 4-second wall-clock alarm. The whole verification has a 29.5-second limit. There is a 2 GiB virtual-memory limit, 29-second CPU limit, 1 MiB file-size limit, and no core dumps. Ordinary `print` output and standard error from submitted code are discarded. A timeout kills the child's process group. This is best-effort process isolation, not an OS security sandbox.

Except for P021 and P045, results are compared with Python `==`. Lists and tuples are kept distinct, including inside nested results. Numeric `1 == True` and `6.0 == 6` therefore pass when equal. Numpy arrays are not accepted as a return value. Numpy scalar values inside an ordinary list or tuple are converted to Python scalars before comparison. P021 must return a list of the correct length, and each value must be within absolute error `1e-6` of the expected float. P045 uses the same absolute tolerance for its scalar result. Nonfinite results fail.

| Task | Inputs tested and expected interpretation |
| --- | --- |
| P001 | Balanced groups, including empty input and nesting to depth 18. Only ordinary spaces are ignored. Return a list of groups with spaces removed. A spaces-only input is not tested. |
| P003 | Lists up to 70 signed operations, including empty, zero, large values and a negative intermediate balance that later recovers. Return whether **any prefix** has negative sum. |
| P021 | Lists of 2–40 finite numbers with unequal minimum and maximum, including duplicates and negative values. Apply `(x-min)/(max-min)` to each input in order. All-equal lists are excluded because the transform is undefined. |
| P044 | Nonnegative integers, including zero, in bases 2–9. Zero must return `'0'`; negative integers are excluded. |
| P045 | Nonnegative integer and float side/height values, including zero. Return `a*h/2`. |
| P049 | Nonnegative exponents through 1,050,000 and positive moduli, including 1, 2, even and composite values. Return `2**n % p`, including `0` whenever `p == 1`. |
| P051 | Strings containing ASCII and some non-ASCII letters, tabs, newlines and carriage returns. Remove only ASCII `aeiouAEIOU`; keep `y/Y` and all other characters. |
| P068 | Nonnegative integer lists up to 70 elements, including empty and duplicates. Return `[smallest_even_value, first_index]`, or `[]`. |
| P079 | Nonnegative integers including 0 and values around `10**31`. Use binary digits framed by `db`; zero is `'db0db'`. |
| P087 | Ragged lists up to 8 rows by 14 columns, including empty rows. Return a list of `(row, column)` tuples, rows ascending and columns descending within each row. |
| P091 | ASCII strings with sentences delimited by `.`, `?`, or `!`, with or without spaces after delimiters. Strip surrounding whitespace from each sentence, then count it only when it starts with capital `I` followed by a space. A sentence consisting only of `I` and one starting with `i ` do not count. `I,` and `I'm` starts are not tested. |
| P097 | Signed integers through about `10**10`. Multiply their decimal last digits, ignoring signs; for example `multiply(-13, 4) == 12`. |
| P108 | Integer lists including empty, zero, negatives and values near `10**85`. Count elements whose digit sum is positive, with the first digit of a negative number treated as negative. |
| P117 | ASCII letters and spaces, including an empty string and repeated spaces. `n` includes zero. Count consonants case-insensitively; `y/Y` are consonants. Return matching words in order. |
| P122 | Nonempty integer lists with valid `1 <= k <= len(arr)`. Include numbers from `-99` through `99`; a minus sign is not a digit. Only the first `k` entries matter. |
| P129 | Permutations of `1..N²` in square grids with `N=2..5`; `k=1..25`. Return the lexicographically least valid path, allowing repeated cells. The minimum path starts at 1 and at each step takes the least-valued adjacent cell. |
| P140 | Strings containing ordinary spaces, tabs, newlines and Chinese characters. Replace a run of one or two ordinary spaces with one or two underscores; replace each run of at least three ordinary spaces with one hyphen. Other whitespace is unchanged. |
| P142 | Integer lists up to 70 elements, including empty and magnitudes to `3*10**9`. Square entries at indexes divisible by 3, cube entries at indexes divisible by 4 but not 3, and leave all other entries as they are. Sum with exact integer arithmetic. |
| P148 | Canonical capitalized names of all eight planets, all ordered pairs, plus invalid names. Return a tuple of planets strictly between the two, ordered from Sun outward; invalid names return `()`. Lowercase and padded names are not tested. |
| P150 | Integers `n` from -101 through 7921, including zero and one. Return `x` only for primes; return `y` for every `n <= 0` and all other nonprimes. |
