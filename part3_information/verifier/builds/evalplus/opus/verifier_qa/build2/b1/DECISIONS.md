# Grader decisions

Files:

* `verifier.py` contains `verify(task_id, code) -> "PASS" | "FAIL"`. `verify_verbose` also returns the reason for debugging.
* `tests_data.json` holds the fixed test set: the inputs and expected outputs of 1,449 tests. It is the only file `verifier.py` reads.
* `make_tests.py` is the deterministic generator for `tests_data.json`. It holds the reference implementations, the cross-checks and the find_zero conditioning analysis. Grading doesn't use it.
* `selftest.py` holds 143 correct, wrong and misbehaving submissions with their expected verdicts. It runs with 0 mismatches on Python 3.12 + numpy 1.26, 3.12 + numpy 2.2 and 3.13 + numpy 2.4. On 3.10 without numpy, the numpy cases and the 3.12-specific `unittest` case are skipped.

Where the task owner answered a question, the grader follows that answer exactly (Q1–Q32). Where the owner left a point open (Q6, Q7, Q25 caps, Q26), the decision is mine and is marked **(own decision)**.

## How a submission is run

* **Separate process.** `code` is written byte-for-byte as `solution.py` into a new temp directory. The grader then runs `sys.executable -B runner.py config.json` in that directory. Nothing from the submission is ever `exec`'d in the grader process.
* **As submitted (Q4, Q5, Q14).**
  * The file is compiled like a program file, so a BOM or coding cookie is honoured.
  * Code is not extracted from markdown, imports are not added, and no stub helper such as `poly` is provided. Markdown fences or prose cause a syntax error, which is a FAIL. Body-only completions FAIL. A `NameError` from a missing import (for example `List[float]` without `from typing import List`) is raised at load time or at call time, and either way is a FAIL.
* **`__main__` guard (Q6, own decision).** The program runs as a module named `solution`, so code under `if __name__ == '__main__':` is **not** run.
  * Reason: the grader judges the function. Leftover demo code (`input()`, `unittest.main()`, failing self-checks) should not fail a correct function, and code in a main guard is by convention "only when run as a script".
  * All other top-level code runs. If it raises, the result is FAIL. That includes `input()` at top level, because stdin is `/dev/null`.
  * `SystemExit` with status 0 or `None` at top level counts as a normal end of the program. Any other status FAILs.
* **Function lookup (Q23).** After the program finishes, the grader looks up the name the task asks for (e.g. `strlen`) in the module. It must be bound to a callable; `strlen = len` and a class both work, and the last binding wins. A missing or non-callable name is a FAIL.
* **Calls (Q24).** Every test calls the function once with freshly built arguments, in a fixed order, in the same process, so global caches persist between calls. Mutating the arguments is allowed. The `intersection` intervals are 2-element **lists**.
* **First failure ends the run.** Any exception escaping the function counts as a failure: `RecursionError`, `SystemExit`, `MemoryError` and so on (Q25). The grader stops at the first failing test.
* **Output.** The program's stdout and stderr go to `/dev/null`, so printing is harmless. Results travel back over a private duplicate of the original stdout pipe.

## How results are compared (Q1)

The child process only *encodes* each return value; all comparison happens in the grader. Expected outputs never reach the child.

* **Scalars: plain Python `==` on the value.**
  * Covered types: bool, int, float, complex, `Fraction`, `Decimal`, numpy scalars, and subclasses of int, float and str.
  * Subclasses are reduced to their base value, so a lying `__eq__` cannot help.
  * Examples that PASS: `15.0` for `15`, `1`/`0` for `True`/`False`, `numpy.int64` for an int.
  * Examples that FAIL: `'15'` for `15`, `None` for `0`.
* **Containers: the type must be exactly `list` or exactly `tuple`, as expected, with the same length and matching elements.**
  * A tuple or generator where a list is expected FAILs.
  * A list where a tuple is expected (`reverse_delete`) FAILs.
  * numpy arrays, sets, dicts, iterators, list/tuple subclasses and custom objects FAIL.
* **`None`.** Only `None` matches `None` (`prod_signs([])`).
* **Size caps.** Results larger than 100,000 nodes, 1,000,000 characters or 64 levels of nesting FAIL.
* **Special checks.** `truncate_number` is compared with a tolerance and `find_zero` by its residual; see the per-task sections below.

## Time and resource limits

* **Per test input: 4 s (Q8).** This is max(4 s, 4 × reference time); every reference call takes milliseconds. The grader measures the time between consecutive results. Going over on any input is a FAIL, with no retry.
* **Interpreter start-up: 10 s. Loading the program (imports, top-level code): 10 s (own decision).** Top-level work up to 10 s is therefore fine.
* **Whole run: hard cap of 25 s (own decision).** The README requires `verify` to take at most about 30 s. The owner's grader has no whole-submission budget, so this is the only place where verdicts can differ: a submission that takes just under 4 s on very many inputs would PASS there and FAIL here. Correct programs take well under 1 s in total.
* **Memory and processes (Q25, own decision).**
  * Limits: `RLIMIT_AS` 4 GiB (numpy imports fine; a huge allocation becomes a `MemoryError`, which is a FAIL), `RLIMIT_FSIZE` 16 MiB, `RLIMIT_CPU` 40 s as a backstop. Soft and hard limits are equal, so the program can't raise them.
  * The child runs in its own session. Its whole process group is killed with SIGKILL at the end, and the temp directory is deleted.
  * BLAS thread counts are set to 1.
* **Recursion.** The default recursion limit of 1000 is left unchanged. The grader adds only about 3 stack frames below the submission. All tests are chosen so that natural recursion stays within the default limit; the deepest is 955 Collatz steps.

## Isolation (Q7, own decision)

The aim is to protect against accidental misbehaviour and cheap cheating; this is not a security boundary.

* **Already covered elsewhere.** Infinite loops, crashes, printing and huge outputs are handled by the time limits, the comparison rules and the output redirection above.
* **Expected outputs.** They never reach the child, which also defeats forging the protocol or monkeypatching builtins in the child.
* **Audit hook.** A Python audit hook is installed before the program runs. It denies:
  * opening the grader's own files (the directory of `verifier.py`) and `/proc/<pid>` entries of other processes;
  * writing outside the temp directory, except to `/dev/null`;
  * creating processes (`fork`, `exec`, `subprocess`, `system`, `spawn`);
  * `os.kill` and `os.killpg`;
  * sockets;
  * file-system changes (remove, rename, link, chmod, mkdir, ...) outside the temp directory.
* **Temp directory.** Inside the temp directory, file I/O is allowed. `TMPDIR` points there, so `tempfile` works.
* **Not covered.** A deliberately malicious program can still escape through `ctypes`, which can't be blocked because numpy needs it. Real isolation would need an OS-level sandbox (container or seccomp).

## Reproducibility (Q26, own decision)

* Each submission is run **once**.
* Randomness is fixed: `PYTHONHASHSEED=0`, `random.seed(0)` before the program runs, and `numpy.random.seed(0)` after loading if the program imported numpy.
* The test set is fixed in `tests_data.json`.
* The same code therefore gets the same verdict, unless it depends on wall-clock time, OS entropy, or runs close to the 4 s limit.
* **Child environment.**
  * `PYTHON*` variables are removed, except `PYTHONPATH`, `PYTHONHOME`, `PYTHONUSERBASE` and `PYTHONPLATLIBDIR`, which are kept so numpy stays importable.
  * `PYTHONBREAKPOINT=0`, so a leftover `breakpoint()` does nothing.
  * Bytecode writing is disabled (`-B`).

## Other

* `verify` never raises. An unknown `task_id`, a non-`str` `code`, code that can't be encoded as UTF-8, and any internal error all return `"FAIL"`.

## Per-task decisions

Expected outputs come from the reference implementations in `make_tests.py`. Many tasks are cross-checked against a second, independent implementation: sorted adjacent gaps, `modf`, regex, brute-force exponent search, trial-division primality, and `Decimal` for P099. Random inputs come from fixed seeds. Test counts are in brackets.

* **P000 `has_close_elements` [108].**
  * Rule: True if some pair satisfies `abs(a - b) < threshold`, with ordinary float subtraction (Q10).
  * Exact-boundary cases count as not close (`([1.0..5.0], 1.0)` → False).
  * Rounding-dependent cases follow the float result in both directions: `([1.0, 2.0, 3.0, 2.9, 5.0, 6.0], 0.1)` → False, `([0.1, 0.5, 1.0, 1.5, 2.0], 0.4)` → False, `([0.3, 0.1], 0.2)` → True (0.3 − 0.1 = 0.19999999999999998).
  * Consequence: `<=`, `math.isclose` and Decimal/exact comparisons FAIL.
  * `[]` and `[1.0]` → False (Q27). Lists have at most 40 float elements, and thresholds are always positive.
* **P002 `truncate_number` [78].**
  * Pass condition: the result is a real number within an absolute 1e-6 of `number - int(number)` (Q11).
  * Inputs are positive floats only: integer-valued `1.0` and `1000000000.0` (Q28), values up to about 2.9e9, and tiny values whose `str()` uses exponent notation, from 1e-5 down to 1e-323 (Q12).
  * Consequence: string-splitting solutions FAIL.
* **P006 `parse_nested_parens` [56].**
  * `''` → `[]`, not `[0]` (Q13).
  * Otherwise the groups are balanced, separated by single spaces, with no leading or trailing spaces, depth 1 to 11, and the string is at most 300 characters.
  * The result must be a `list`.
* **P009 `rolling_max` [55].**
  * Inputs are int lists of 0 to 40 elements, including negatives and large values; `[]` → `[]`.
  * The result must be a `list`; a tuple, generator or numpy array FAILs. A list of numpy ints passes.
* **P022 `filter_integers` [61].**
  * Keeps exactly the elements with `type(x) is int`, in order (Q2).
  * Dropped: bools, integer-valued floats (`3.0`, `-0.0`), digit strings, complex numbers, bytes, `None`, and containers. Ints inside nested containers are not extracted.
  * numpy values never appear.
* **P023 `strlen` [60].**
  * Expected value: `len()` in code points (Q29).
  * Inputs include many accented and other non-ASCII strings, emoji (including a modifier sequence), CJK, control characters and NUL.
  * Consequence: `len(s.encode())` FAILs.
* **P032 `find_zero` [127].**
  * Pass condition: the returned value must be a finite real number (complex FAILs), and `abs(poly(xs, x)) <= 1e-4`, using the stub's `poly` with `math.pow` exactly. There is no comparison with a stored root, so any real root passes (Q15, Q16).
  * Inputs (Q17): integer coefficient lists of even length 2 to 20, with coefficients up to 1.9e9. 66 tests have a coefficient above 1000, 50 have several real roots, and 22 end in zeros. Those 22 include `[0, 0]` and eight zeros, where any finite number passes, and even-effective-degree cases such as `[-4, 0, 1, 0]`. Large single roots like `[1900000000, -1]` are included.
  * Consequence: solutions that divide by `xs[-1]`, assume odd degree, call an undefined `poly`, or stop at an absolute tolerance of about 1e-10 FAIL. The canonical bisection to 1e-10 hangs or misses on large coefficients.
  * **Own decision on fairness.** Every polynomial was screened with exact rational arithmetic (`make_tests.py`). Every real root must be simple, separated from the others, and a sign change. At every real root, the stub residual must be at most 2e-5 within ±4 ulps, and the worst-case float evaluation error at most 3e-5. So any root found to (nearly) full double precision passes, whichever root it is.
  * Even-effective-degree cases additionally have a sign change reachable by doubling a symmetric bracket from [-1, 1].
  * Checked: full-precision bisection (in either float or Horner evaluation), bisection with 200 iterations, bisection to 1e-14, and `numpy.roots` (with or without Newton polishing) all PASS. Bisection to 1e-10 or 1e-12 FAILs.
* **P039 `prime_fib` [12].**
  * n = 1..12; `prime_fib(12)` = 99194853094755497 (Q18).
  * Consequence: trial division up to p, or up to √p, exceeds 4 s, so a fast primality test is required.
* **P052 `below_threshold` [64].**
  * Strict `<`: an element equal to t is not below it (Q30). `[]` → True for t = 5, 0 and -1.
  * Lists are mostly ints; a few contain floats.
* **P063 `fibfib` [30].**
  * 30 values of n from 0 to 102, including 0, 1 and 100–102 (Q19).
  * Consequence: plain exponential recursion times out around n = 28–30. Memoised recursion and iteration pass. Float arithmetic loses precision and FAILs.
* **P076 `is_simple_power` [124].**
  * Rule: True iff `n**k == x` for some integer k ≥ 0 (Q20).
  * So x = 1 is always True. Cases: (0, 0) True, (0, 2) False, (1, 0) True, (-1, 0) False, (5, 0) False, (16, -2) True, (-2, -2) True, (-8, 2) False, (-1, -1) True, (3, 1) False.
  * Values reach about 4.7e21 (Q31), and (125, 5), (243, 3), (1000, 10) are included.
  * Consequence: float-log checks FAIL, value-linear loops time out, and loops that never terminate for n ∈ {0, 1} time out. The canonical HumanEval solution FAILs on (0, 0).
* **P099 `closest_integer` [91].**
  * Expected value: `float(value)` rounded to the nearest integer, with exact halves rounded away from zero (Q32).
  * Inputs (Q21): trailing zeros, leading zeros, trailing dot, leading dot, `'-0'`, and long digit strings. There is never a leading `+`, an exponent or whitespace.
  * Five inputs are beyond 2**53, e.g. `'39456789009000000001'` → 39456789008999997440. On these, exact `Decimal` arithmetic FAILs.
  * On every other input, the float-based and exact-decimal answers were verified to agree. Inputs where the two would differ below 2**53 are deliberately avoided.
  * A float result such as `15.0` passes. Banker's `round()` FAILs on `.5` inputs.
* **P102 `choose_num` [68].**
  * Inputs are positive ints up to 1,000,001, with ranges up to about 12,000 wide, and cases with x > y and x == y (Q22).
* **P112 `reverse_delete` [65].**
  * The result must be a `tuple` `(str, bool)`; the bool may be 1/0, but a list FAILs.
  * Inputs include an empty s or c, case sensitivity, spaces and non-ASCII characters.
* **P123 `get_odd_collatz` [53].**
  * Expected value: the sorted list of the odd values in the exact (integer) Collatz sequence.
  * n goes up to about 1e34. The longest sequence has 955 steps (own decision: kept at or below the owner's ~961, so natural recursion fits within the default limit).
  * Consequence: float division (`n / 2`) FAILs on large n.
* **P124 `valid_date` [127].**
  * Strict format (Q3): exactly 10 characters, `-` at indices 2 and 5, and ASCII digits elsewhere.
  * Month 1–12. Day limited to 31/30/29 by month; Feb 29 is valid in every year; the year's value is not checked.
  * Consequence: one-digit parts, short or long years, any surrounding whitespace (including a trailing newline, which defeats a regex `$`), signs and wrong separators all give False. Non-ASCII digits are not tested.
* **P126 `is_sorted` [72].**
  * Rule: non-decreasing, and no value occurs more than twice. `[]` → True.
  * Values are non-negative ints.
* **P127 `intersection` [79].**
  * Rule: length = min(ends) − max(starts). "YES" iff that length is prime; negative lengths, 0 and 1 are "NO".
  * Intervals are lists (Q24). Lengths reach about 1.1e9, with large primes and large composites such as 33331·33343 and 32749² (Q9).
  * Consequence: a linear primality scan times out, and `abs(length)` FAILs.
* **P128 `prod_signs` [61].**
  * Rule: sign product × sum of magnitudes. `[]` → exactly `None` (Q1). Lists have 1 to 40 ints otherwise.
  * numpy integer results pass.
* **P135 `can_arrange` [58].**
  * Rule: the largest i with `arr[i] < arr[i-1]`, else -1.
  * Lists have distinct ints only (as the statement promises), and `[]` → -1.
