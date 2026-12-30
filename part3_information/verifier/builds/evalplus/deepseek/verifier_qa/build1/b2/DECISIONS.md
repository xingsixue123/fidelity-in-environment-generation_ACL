# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`.  It knows the 20 task ids in
this batch; any other id, or any non-string argument, returns `FAIL`.

## Execution model

- Submitted source is `compile`d and `exec`d exactly as given in a fresh subprocess
  (`sys.executable -I -c ...`).  There is no preprocessing: markdown fences are a `SyntaxError`,
  and a missing `List` import is a `NameError`; both are `FAIL`.
- The child runs in a throw-away working directory with a scrubbed environment
  (`PYTHONPATH`/`PYTHONHOME` removed, `PWD`/`HOME`/`TMPDIR` redirected) and `-I` (isolated mode,
  so the grader directory is not importable).  Its stdin receives only the task's argument lists;
  expected answers are never sent to it.  Its stdout/stderr are discarded.
- A per-call alarm limits each function call to 4 s.  Module-level (import-time) code gets at most
  6 s.  The child has a 14 s overall budget and the parent kills the whole process group after
  18 s.  A missing function, syntax error, import-time error, crash, timeout, or a process that
  produces no complete result is `FAIL`.
- Timing is intentional: naive exponential `fib`, linear scanning in `iscube`, and enumerating
  bracket subsequences in `is_nested` fail on the large inputs below.
- The runner writes tagged JSON for the returned values and hard-exits.  The parent reconstructs
  only exact builtin values (plus numpy scalars and dict subclasses) and never calls a submitted
  `__eq__`, `__iter__`, or `__repr__`.  Stray prints are harmless.  Deliberate attempts to break
  process isolation are not a supported attack model; the isolation above stops the ordinary
  routes (reading files next to the grader, importing the grader, seeing the result path in argv).

## Comparison

- Expected and actual are compared with plain Python `==`, recursively for list/tuple/dict.
- `bool`/`int`/`float` are interchangeable when `==` holds (so `1`/`0` pass for `True`/`False` and
  `55.0` passes for `55`).  A `Counter` equal to the expected `dict` passes, and numpy scalars
  (`np.int64`, `np.floating`, `np.bool_`) are normalized to their builtin equivalents.
- A `list` is never equal to a `tuple` (so `even_odd_palindrome` must return a tuple and
  `sort_array` a list).
- Whenever the *expected* value is a `float`, an absolute difference of at most `1e-6` is also
  accepted; this applies inside containers too.  Integer expected values require exact equality.
- Unsupported object types (arbitrary classes, sets, arrays, ...) are treated as unequal.

## Per-task decisions

**P015 `string_sequence`** - `n` in `[0, 1, ..., 1_000_000]`, including `0` and `1_000_000`.
Expected exactly `"0 1 ... n"` (single spaces).  Negative `n` is not tested.

**P019 `sort_numbers`** - Input is a string of `zero`..`nine` words separated by single spaces,
with no leading/trailing spaces; `""` is tested and must return `""`.  Repeated words are kept.
Sorting is by numeric value (not lexicographic).  Invalid words are not tested.

**P028 `concatenate`** - Any list of strings, including `[]`, `[""]`, empty elements, and strings
containing spaces/punctuation.  Expected is the exact concatenation.

**P035 `max_element`** - Non-empty lists of integers, floats, or mixed int/float, including
duplicates, negatives, and integers around `10**30`.  The expected value is `max(l)`, compared
with `==` (float tolerance when the expected maximum is a float).  Strings and empty lists are
not tested.

**P043 `pairs_sum_to_zero`** - Lists of integers, including `[]` and singletons.  "Distinct" means
distinct positions: `[0, 0]` and any list with two zeros is `True`; a single zero (e.g.
`[1, 3, 5, 0]`) is `False`.

**P047 `median`** - Non-empty lists of ints and floats (about a third of the cases contain floats).
The true median is required; even-length lists must give the real mean (`2.5`, not `2`).  Type
does not matter under `==`; float results are accepted within `1e-6`.

**P053 `add`** - Integer operands plus a few bools (`add(True, True) == 2`).  No floats.  Sums are
exact, including integers around `10**29`; bools are treated by their integer value.

**P055 `fib`** - Every `n` from `0` through `86`, plus `False` and `True`
(`fib(False) == 0`, `fib(True) == 1`).  Results must be exact integers, e.g.
`fib(86) == 420196140727489673`; a float Binet formula fails and naive recursion times out.

**P064 `vowels_count`** - Strings of plain ASCII letters in either case, including `""`.  Vowels
are `aeiouAEIOU`; additionally a final `y`/`Y` counts.  Non-letters, accented characters, and
other non-ASCII letters are not tested.

**P075 `is_multiply_prime`** - All `a` in `[-102, 99]` (including zero and negatives).  For
`a >= 2`, true iff `a` has exactly three prime factors *with multiplicity* (`8 = 2*2*2` and
`12 = 2*2*3` are true).  Everything `<= 1` is `False`.  Nothing at or above `100` is tested.

**P077 `iscube`** - Integers with `|a|` up to about `10**26`, including 67 negative inputs.
True iff `a` is exactly `k**3` for an integer `k` (so `-1`, `-8`, `0` are true).  Exact
integer checking is expected; the linear-scan solution times out.

**P095 `check_dict_case`** - Non-empty dictionaries with string keys (the empty dict is tested and
returns `False`).  Returns true iff every key satisfies `str.islower()` or every key satisfies
`str.isupper()`.  Keys with no cased letters (`""`, `"1"`, `"2019"`, `"_"`, `"$"`) satisfy
neither and force `False`; keys mixing letters with digits/underscores/symbols are judged on
their letters (`"first_name"` and `"or$50,00ange"` are lower case).  Values are irrelevant.

**P107 `even_odd_palindrome`** - `n` from `1` through `1000`, including every `1..200` and the
boundaries.  Counts palindromes in `1..n` (inclusive) by parity and returns
`(even_count, odd_count)` as a tuple.  A list is not accepted.

**P111 `histogram`** - Strings of single lowercase letters separated by spaces, including `""`,
runs of spaces, and leading/trailing spaces.  Empty tokens are ignored (`split()` semantics).
Return a dict of exactly the most frequent letter(s).  Strings made only of spaces are not
tested.

**P116 `sort_array`** - Mostly non-negative integer lists (including `[]`), with exactly one
negative input, `[-2, -3, -4, -5, -6]`.  Sort by the number of 1-bits of the *absolute value*,
then by ascending signed value; e.g. `[1,5,2,3,4] -> [1,2,4,3,5]` and
`[-2,-3,-4,-5,-6] -> [-4,-2,-6,-5,-3]`.  The result must be a list.

**P121 `solution`** - Non-empty lists of integers, including negatives.  Sum elements that are
odd and sit at 0-based even positions (`0, 2, 4, ...`).

**P125 `split_words`** - If the text contains whitespace (spaces and newlines occur; tabs/carriage
returns do not), split like `str.split()` (runs collapse, no empty tokens).  Otherwise, if it
contains a comma, split on commas (tested comma inputs never have empty pieces).  Otherwise
return the number of lowercase letters at an odd alphabet index (`a=0`, so `b,d,f,...`).
Uppercase/non-letters are ignored by the counting branch.  `""` returns `0`.

**P131 `digits`** - Positive integers.  Product of the odd decimal digits; if there is no odd
digit, return `0`.  A digit `1` is odd (e.g. `digits(10) == 1`).

**P132 `is_nested`** - Strings of only `[` and `]`, up to 469 characters (many over 300).
True iff some **contiguous** substring is a balanced bracket sequence with nesting depth at
least 2.  Thus `"[[]]"`, `"[[][]]"`, `"[[]][["` are true, while `"[][]"`, `"[][]]"`,
`"[][][]"`, and `"[[][]["` are false (subsequence readings are not used).

**P160 `do_algebra`** - `operator` is a non-empty list from `+ - * // **`; `operand` has exactly
one more non-negative integer.  Build the expression by interleaving them and evaluate with
Python's normal precedence and associativity: `*`/`//` bind tighter than `+`/`-`, `**` binds
tightest and is right-associative, and `//` floors.  Example:
`2 + 3*4 - 5 == 9` (left-to-right evaluation fails).
