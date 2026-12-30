# Hidden grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  Every task id in
this batch (`P001 P003 P021 P044 P045 P049 P051 P068 P079 P087 P091 P097 P108
P117 P122 P129 P140 P142 P148 P150`) is supported; any other id, a non-string
`code`, a crash, a timeout, or a missing function returns `FAIL`.

## Execution model

- The submitted text is compiled and executed **exactly as submitted**.  No
  imports or statements are prepended.  In particular, using `List` in an
  annotation without importing it raises `NameError` and fails.  A leading
  UTF-8 BOM is ignored, just as Python ignores one when reading a source file.
- Code wrapped in Markdown fences or surrounded by prose is not valid Python and
  fails; nothing is extracted.
- The whole program text runs in a fresh `sys.executable` subprocess (never in
  the grader process), with a fresh temporary working directory.  Unconditional
  top-level code runs and any top-level exception is a failure.  `__name__` is
  set to `"__submission__"`, so `if __name__ == "__main__":` demo blocks do not
  run; the function must be defined at module level.
- All test inputs for one `verify` call run sequentially in that one subprocess.
  Each input is decoded fresh, so mutating an argument cannot affect later
  inputs.  Global state can persist between calls (a submission whose state
  leaks and changes results can therefore fail); this was left unspecified by
  the owner.
- Only the returned value is checked; mutating arguments is tolerated.
- Time limits: 4 s for top-level execution and 4 s for each individual test
  call (implemented with `SIGALRM`; a timeout kills the run).  There is also an
  overall subprocess wall-clock cap of 28 s.  The reference answers take
  milliseconds, so the practical per-input limit is 4 s.  Slow-but-correct
  polynomial solutions pass on the small test sizes; brute-forcing all `4**k`
  paths in `P129` does not.
- Resource limits (best effort): 2 GiB address space, 27 s CPU, 32 MiB maximum
  file size, stdin from `/dev/null`, stdout/stderr discarded, new process
  session.  The grading environment supplies no network.
- Tests are a single fixed deterministic set; there are no random inputs and no
  alternate hash seeds.  `PYTHONHASHSEED=0` is set.  Nothing outside the fixed
  set is tested.

## Value comparison

- Values cross the process boundary as tagged JSON; the parent never unpickles
  untrusted data.  The expected answers exist only in the parent process, so a
  submission cannot read them (at most it can hard-code answers for the fixed
  inputs, which still requires producing the correct values).
- Outputs are compared with Python `==` semantics, structurally:
  - `1` / `0` passes for expected `True` / `False`; `6.0` passes for expected
    `6` wherever the float is exactly equal.
  - A list result is required where the statement says list, and a tuple result
    where the statement says tuple.  A tuple never equals a list, so lists for
    `P087`/`P148` fail and a tuple for `P021` fails.
  - NumPy arrays are rejected even where their elements are right (they are not
    Python lists/tuples and do not compare with `==` unambiguously).  Exact
    numeric scalars (`int`, `float`, `Fraction`, NumPy integer/float scalars)
    are accepted when `==` holds.
- `P021` and `P045` are the only float-output tasks.  They use an absolute
  tolerance of `1e-6` per value, element by element, with the list length
  required to match exactly for `P021`.  `P021` does not need to produce exactly
  `0.0` and `1.0`.
- Unsupported, cyclic, unreasonably large, or otherwise unencodable return
  values fail.

## Per-task decisions

### P001 `separate_paren_groups`
Ignore U+0020 spaces, split a balanced input into its top-level groups, and
return their strings with spaces removed.  `''` is tested and returns `[]`; a
spaces-only string is not tested.  Inputs are valid balanced concatenations,
with nesting up to depth 18 and strings up to about 650 characters.

### P003 `below_zero`
Running balance starts at 0; return `True` exactly when some prefix sum is
negative (touching 0 is not below zero).  `[]` is tested and returns `False`.
Lists up to about 70 integers, values up to `1e9` in magnitude, are tested.

### P021 `rescale_to_unit`
Reference transform is `(x - min) / (max - min)`.  Lists have at least two
elements and distinct minimum/maximum (no division-by-zero case is tested).
Return value must be a list; a tuple or NumPy array fails.  Tolerance `1e-6`.
Lists up to 70 elements, including duplicates, negatives, reversed order and
small floats, are tested.

### P044 `change_base`
`x >= 0`, base in 2..9 (negative `x` is never tested).  `change_base(0, b)` is
tested for every base and must return `'0'` (the empty string fails).  Values up
to about `1e9` and many base boundaries are tested.

### P045 `triangle_area`
Reference is `a * h / 2`.  Positive integer and float side/height values are
tested.  Numeric output compared with absolute tolerance `1e-6`; a tuple or
list fails.

### P049 `modp`
Compute `2**n mod p`.  `p` may be composite or even, `p = 1` is tested, and for
`p = 1` (including `modp(0, 1)`) the answer must be `0`.  `n` and `p` go up to
about `1.05e6`; an O(n) loop or direct `2**n % p` is fast enough.  `n >= 0`.

### P051 `remove_vowels`
Remove only ASCII `aeiouAEIOU`.  `y`/`Y` are not vowels and are kept.  Tabs,
newlines, carriage returns and non-ASCII characters (e.g. accented/Cyrillic
letters) are preserved.  `''` returns `''`.  Strings up to about 650 characters.

### P068 `pluck`
Return `[smallest_even_value, first_index_of_that_value]`, searching left to
right; zero is even.  `[]` for an empty array or no even value.  Empty input is
tested even though the statement's constraint says length >= 1, because the
statement explicitly defines the empty-array behaviour.  Lists up to about 70
non-negative integers, values up to about `1e9`, are tested.

### P079 `decimal_to_binary`
Return `'db' + binary_digits + 'db'`.  `decimal_to_binary(0)` is tested and must
return `'db0db'`.  Non-negative inputs, including about `1e31` and `2**100`, are
tested.

### P087 `get_row`
Return a list of `(row, column)` **tuples**.  Rows are in ascending order and
columns within a row in descending order.  Ragged rows, empty rows, negative
targets, repeated targets, `[]`, and an 8x14 grid are tested.  A list of lists
fails.

### P091 `is_bored`
Split on any of `.`, `?`, `!`; strip surrounding whitespace from each sentence;
a sentence is a boredom iff it then starts with the two-character prefix `"I "`
(capital I followed by a space).  Consequences that are tested:
- `is_bored('I') == 0` (just `I` does not count) and `is_bored('I ') == 0`.
- Lowercase `'i '` does not count.
- Leading whitespace at the very start is ignored (`' I am here'` counts).
- No space after a delimiter still starts a new sentence (`'Hi.I am here'`
  counts).
- `I,` and `I'm` are not tested.
Inputs use plain ASCII spaces and punctuation only (no tabs/newlines); a few
sentences are separated or padded with more than one space.

### P097 `multiply`
Return the product of the decimal unit digits, ignoring signs:
`(abs(a) % 10) * (abs(b) % 10)`.  Negative inputs are tested heavily, e.g.
`multiply(-13, 4) == 12` (not Python's `-13 % 10 == 7`).  Zero and values around
`1e10` are tested.

### P108 `count_nums`
Count elements whose signed digit sum is strictly greater than 0.  For a
negative number the first digit is negative: `-123` has digits `-1, 2, 3` and
sum 4, so it counts; `-11` sums to 0 and does not; `0` does not.  Arrays up to
about 70 elements and individual integers up to about `1e85` are tested.

### P117 `select_words`
Split on spaces (inputs use single spaces only) and return, in order, the words
containing exactly `n` consonants.  Vowels are ASCII `aeiouAEIOU`; `y`/`Y` are
consonants.  `n = 0` is tested and returns words with no consonants (e.g.
`select_words('a', 0) == ['a']`).  `''` returns `[]`.  Case is preserved.

### P122 `add_elements`
Sum entries among the first `k` whose absolute value has at most two decimal
digits: `abs(x) <= 99`.  The sign is not a digit, so `-45` is a two-digit value
and is included, while `100` and `-100` are excluded.  Non-empty arrays up to
70 entries, negative two-digit values, boundaries `-100/-99/99/100`, and large
values are tested.

### P129 `minPath`
Return the lexicographically smallest length-`k` walk as a list of cell values,
starting anywhere, moving to edge-neighbours, revisiting allowed and staying on
the grid.  Grids are `N x N` with `N` from 2 to 5, values `1..N*N` exactly once,
and `k` from 1 to 25.  With revisits, the answer starts at 1, moves to 1's
smallest neighbour, returns to 1, and alternates; an exact suffix DP is used as
the reference.  A tuple fails.  `k = 25` is tested so exhaustive `4**k` search
times out.

### P140 `fix_spaces`
Only U+0020 is a space.  A run of 1 or 2 spaces becomes that many underscores; a
run of 3 or more spaces becomes a single `-`.  Tabs, newlines, carriage returns
and non-space Unicode (including Chinese characters) are unchanged.  Empty
strings, leading/trailing runs, multiple mixed runs, and strings with tabs,
newlines and Chinese text are tested.

### P142 `sum_squares`
Indices are 0-based.  If `i % 3 == 0`, add `x**2`; otherwise if `i % 4 == 0`,
add `x**3`; otherwise add `x`.  Indices divisible by both 3 and 4 are squared
(the `% 3` branch wins).  Results must be exact integers (a float result can
pass only when it is exactly equal); large values up to `3e9` are tested so
float-based arithmetic loses precision and fails.  Lists up to 70 entries.

### P148 `bf`
Exact, case-sensitive names among `Mercury, Venus, Earth, Mars, Jupiter,
Saturn, Uranus, Neptune`.  Return a **tuple** of planets strictly between the
two orbits, sorted from the Sun, regardless of argument order.  Invalid names
(including `'Pluto'`, `''`, misspellings, and both-invalid pairs) return `()`.
All 64 ordered valid pairs are tested.  Lowercase or space-padded names are not
tested (per the task owner).  A list fails.

### P150 `x_or_y`
Return `x` iff `n` is prime, otherwise `y`.  `n <= 0` (down to `-101`), `0`, and
`1` are not prime and must return `y`; `2` is prime.  `n` is at most 7921
(including the prime 7919 and the composite 7921 = 89*89).  `x` and `y` may be
arbitrary values; integer, string and `None` values are tested, and the returned
object is compared with `==`.
