# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  The twenty
task ids are `P001`, `P003`, `P021`, `P044`, `P045`, `P049`, `P051`, `P068`,
`P079`, `P087`, `P091`, `P097`, `P108`, `P117`, `P122`, `P129`, `P140`,
`P142`, `P148`, `P150`.

## How a submission is run

- One fresh child process is started with `sys.executable -I -B` for each
  `verify` call.  The submitted source is never executed in the grader's
  process.  The child is started in its own session (so a hang can be killed
  as a group) with stdin/stdout/stderr disconnected from the grader.
- The whole source text is `exec`ed exactly as submitted, under the module name
  `"__submission__"`.  Thus ordinary top-level code runs and any exception in
  it is a FAIL.  A guarded `if __name__ == "__main__":` block does **not** run
  because that is how a function module is normally imported; unguarded demo
  code still runs and can fail the submission.
- Nothing is prepended, imported, extracted or repaired.  In particular a
  missing `from typing import List` raises `NameError` and FAILs, and source
  wrapped in Markdown fences or prose is not valid Python and FAILs.
- The function name must exist in the resulting namespace and be callable.
- All fixed test cases run sequentially in the one child process, so module
  state can persist between calls.  Only returned values are checked; mutating
  the arguments is allowed.
- Each test input has a 4 s wall-clock limit (`max(4 s, 4 x reference time)`;
  every reference call takes milliseconds, so the practical limit is 4 s).
  Executing the submitted module body has a 15 s limit.  The whole `verify`
  call has a 27 s outer limit; if that is exceeded the submission FAILs.
  A single hung input therefore fails in about 4 s and a hung top level in
  about 15 s.
- Best-effort resource limits: 4 GiB address space, 25 s CPU, 64 MiB maximum
  file size, no core dumps.  The child runs in a throw-away temporary working
  directory.  The test plan (including expected answers) is read into memory
  and deleted from disk before the submitted code is executed.  These are
  limits, not a full OS sandbox; a fully adversarial submission is out of
  scope for this grader.
- Every verification uses exactly the same fixed inputs.  There is no random
  testing and no variation of hash seeds between runs (`PYTHONHASHSEED=0`).

## Output comparison

- Ordinary results use Python `==`, so `1`/`0` pass for `True`/`False`, and
  `6.0` passes where the expected integer is exactly `6`.  A result of the
  wrong container kind is rejected even when Python might compare it loosely:
  a list-returning task must return a `list`, and a tuple-returning task must
  return a `tuple`.  Consequently `[row, col]` lists for P087, a list for P148,
  a tuple for a list-valued result, and a NumPy array for P021 FAIL.
- P021 and P045 are compared with absolute tolerance `1e-6` per value:
  element by element for P021 (the result must be a list of the right length)
  and directly for P045.  P021 does not have to produce exactly `0.0`/`1.0`.
- Integer results are compared exactly.  This is intentional in P142: a
  float-based accumulator loses precision on the large-value tests and FAILs.

## Per-task choices

All expected values are produced by the reference implementations embedded in
`verifier.py`, which follow the literal statements and the owner's
clarifications.  Only U+0020 is treated as a space by the string tasks, and only
ASCII `aeiouAEIOU` are vowels.

- **P001**: spaces are removed and balanced groups are returned in order.
  `'' -> []` is tested; a spaces-only string is not tested.  Cases include
  adjacent groups, empty groups removed by space stripping, and nesting depth
  18.  Output must be a list of strings.
- **P003**: returns `True` as soon as a prefix sum is negative (even if the
  final balance recovers).  The empty list and values up to +/-1e9 are tested.
  Numeric `1`/`0` are accepted for `True`/`False` via `==`.
- **P021**: `(x - min) / (max - min)`, lists of at least two elements with a
  non-zero range.  Output must be a list; values compared with 1e-6 tolerance.
- **P044**: non-negative `x` and bases 2..9 only.  `change_base(0, b)` is tested
  for every base in 2..9 and must return the string `'0'` (not `''`).
- **P045**: `a * h / 2`, scalar result with 1e-6 absolute tolerance.
- **P049**: `2**n mod p`.  `n` reaches 1,048,576 and `p` reaches about 1e6.
  Composite and even `p`, `p = 2`, and `p = 1` are tested; `modp(n, 1) == 0`
  for all tested `n`.  An O(n) or big-integer solution is fast enough.
- **P051**: removes only ASCII vowels; `y`/`Y` are kept.  Tabs, newlines and
  carriage returns are kept unchanged.  Empty and repeated-vowel strings are
  included.
- **P068**: returns `[smallest_even_value, first_index]`, or `[]` when there is
  no even value (including the example's empty list).  Node values are
  non-negative; inputs are up to 70 elements.
- **P079**: returns `'db' + binary + 'db'` for non-negative integers.
  `decimal_to_binary(0) == 'db0db'` is tested.  Values up to about 1e31.
- **P087**: returns a list of `(row, column)` tuples, rows ascending and
  columns descending within a row.  Ragged rows, empty rows, duplicates,
  negative/zero/large search values, and an 8x14 grid are tested.
- **P091**: split on `.`, `?`, `!`; strip surrounding whitespace from each
  sentence; a sentence counts only if it then starts with capital `I` followed
  by U+0020.  `is_bored('I') == 0` and lowercase `i ` prefixes are tested and
  do not count.  Leading whitespace and a delimiter with no following space
  are handled (`' I am here'` and `'Hi.I am here'` both count).  Sentences
  beginning `'I,'` or `"I'm"` are deliberately not tested.
- **P097**: product of decimal unit digits ignoring sign, i.e.
  `(abs(a) % 10) * (abs(b) % 10)`.  `multiply(-13, 4) == 12` and many other
  negative inputs are tested.  Magnitudes reach about 1e10.
- **P108**: counts elements whose signed digit sum is > 0.  For a negative
  number the leading digit is negative (`-123` has digits `-1,2,3`).  Thus
  `-11` has sum 0 and does not count.  Integers reach about 1e85.
- **P117**: splits on runs of whitespace into words; a consonant is any letter
  other than ASCII `aeiouAEIOU`, so `y`/`Y` are consonants.  `n = 0` is valid
  and returns words with no consonants.  Empty strings, mixed case, multiple
  spaces, and long repeated sentences are tested.
- **P122**: sums the first `k` elements whose absolute value has at most two
  decimal digits, i.e. `abs(x) < 100`.  The sign is not a digit, so `-10`
  through `-99` are included; `100` and `-100` are not.  `k` is at most
  `len(arr)`.
- **P129**: grids are `N x N` with `N = 2..5` and each value `1..N*N` exactly
  once; `k` ranges up to `N*N` (25).  The reference uses the greedy
  lexicographically-minimal walk (start at the unique minimum cell, then
  repeatedly take the smallest-valued neighbour); the graph is connected and
  revisits are allowed, so this is optimal.  Exponential path enumeration is
  not fast enough on the `k = 25` tests and FAILs by timeout.
- **P140**: each maximal run of U+0020 becomes one `_` per space for runs of
  one or two, and a single `-` for runs of three or more.  Tabs, newlines,
  carriage returns and Chinese characters are left unchanged.
- **P142**: index multiple of 3 -> square; otherwise index multiple of 4 ->
  cube; otherwise unchanged.  Empty and negative lists are tested.  The sum is
  exact integer arithmetic; large values near 3e9 are included specifically to
  reject float-based accumulation.
- **P148**: exact, case-sensitive planet names in solar order.  Returns a tuple
  of strictly intermediate planets, sorted outward, and `()` for an invalid
  name or for the same planet.  All 64 valid ordered pairs and several invalid
  names (`Pluto`, `''`, misspellings) are tested.  Lowercase and
  space-padded names are not tested.
- **P150**: returns `x` exactly when `n` is prime, otherwise `y`.  `n <= 0` is
  tested heavily and must return `y` (including `0`, `1`, and negative values
  down to `-101`).  `n` reaches 7921; O(n) trial division is fast enough.

