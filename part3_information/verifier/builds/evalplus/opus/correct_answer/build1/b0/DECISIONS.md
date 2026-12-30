# Grader decisions

`verifier.py` exposes `verify(task_id, code) -> "PASS" | "FAIL"`. There are no data files. Test inputs come from
fixed-seed generators inside `verifier.py`, and expected outputs come from reference implementations written for
this grader. Those implementations were checked against the provided example answers: they agree on all
inputs. `selftest/` holds the scripts used to check the grader (cross-check, mutants, robustness, concurrency).

## General policy (all tasks)

* **Execution.** The submission runs in a new subprocess (`sys.executable -c <harness>`) inside a temporary
  directory. stdin is `/dev/null`; stdout and stderr are discarded, so printing is harmless. The process gets its
  own session, and the whole process group is killed afterwards. Limits: address space 4 GiB, CPU time 40 s, file
  size 256 MiB. The module executes with `__name__ == "solution"`, so `if __name__ == "__main__":` blocks do not run.
* **Time limit.** 10 s wall clock for one run, which covers loading the module and every test of the task. Each
  provided reference answer finishes in under 0.1 s, so the limit leaves a margin of over 100×. Only hangs or
  exponential or quadratic-blowup solutions run out of time.
* **FAIL conditions:** syntax error; an exception or `SystemExit` while loading the module (failing top-level
  asserts and `input()` count too); a missing or non-callable function; any exception from any test call;
  timeout; crash or missing result file; a wrong value or a wrong type on any test.
* **Arguments.** Calls are positional, with fresh copies of the inputs for each call, so a submission may mutate
  its arguments.
* **Comparing results.** Results go to the parent as type-tagged JSON and are compared there, never inside the
  untrusted process.
  * **Containers.** `list` and `tuple` must match exactly what the statement asks for. Subclasses such as
    `namedtuple` count as their base type.
  * **Scalars.** `str` must be `str`, a boolean result must be `bool`, and an integer result must be `int`.
    `bool` is not accepted for `int`, `int` is not accepted for `bool`, and `float` is not accepted for `int`
    (for example, `16.0` for 16 fails).
  * **numpy scalars.** `numpy.integer`, `numpy.floating` and `numpy.bool_` count as `int`, `float` and `bool`.
    Arrays and any other types fail.
  * **Floating-point tasks.** Only P021 and P045 compare with a tolerance. Their results may be `int` or `float`.
  * **Other tasks.** The comparison is exact.
* **Ambiguous edges.** Where the statement is truly ambiguous and plausible correct readings differ, the tests
  **avoid** that edge rather than pick a side. Where the statement settles an edge, the tests include it even if a
  well-known implementation gets it wrong. These cases are marked below.

## Per task

**P001 `separate_paren_groups`** (180 tests). Input: any string made of `(`, `)` and spaces that, with spaces
removed, is a sequence of balanced top-level groups. This includes `""`, all-space strings, spaces inside groups,
groups next to each other with no space (`"()()"`), and leading or trailing spaces. Strings are up to about
1000 characters. Expected: a `list` of the top-level groups in order, with spaces removed. Exact compare.

**P003 `below_zero`** (264 tests). Input: a `list` of `int`, possibly empty, up to 1501 elements, including
balances that touch exactly 0 and big ints. Expected: `True` if some prefix sum is `< 0`. The result must be a
`bool`; returning 0 or 1 fails.

**P021 `rescale_to_unit`** (212 tests). Input: a `list` of at least 2 floats with `max > min`. A list of equal
values cannot meet "smallest→0 and largest→1", so it is excluded. Values are within ±1000 and the range is at
least 1e-3. Duplicates and negative values are included. Expected: `(x-min)/(max-min)`. The result must be a
`list` of the same length. Each element is compared with `math.isclose(rel_tol=1e-9, abs_tol=1e-6)`, and
non-finite elements fail.

**P044 `change_base`** (239 tests). Input: `0 <= x <= 10**18`, `2 <= base <= 9`. Negative x and base < 2 are
excluded; the provided reference returns `None` for them. Expected: the standard digit string with no leading
zeros. **Decision: `change_base(0, b) == '0'`.** Zero is a valid int, `'0'` is its representation, and the
provided reference does the same. An implementation that returns `''` for 0 fails. Exact `str` compare.

**P045 `triangle_area`** (170 tests). Input: positive side and height, either ints (1..1000) or floats
(0.01..100). Expected: `a*h/2`. The result may be `int` or `float`, compared with `rel_tol=1e-9, abs_tol=1e-9`.
Integer division (`//`) fails.

**P049 `modp`** (178 tests). Input: `n >= 0` (up to 1e5), `p >= 1` (up to about 1e18, plus `2**64+1`).
Expected: `pow(2, n, p)`, an `int` in `[0, p)`. **Decision: p = 1 is valid, so `modp(0, 1) == 0`.** A loop that
starts at `ret = 1` and never reduces it returns 1 there and fails. Large n (1101 from the docstring, and up to
1e5) rules out float or `math.pow` and linear-recursion approaches, while O(n) loops are fast enough. Exact
`int` compare.

**P051 `remove_vowels`** (219 tests). Input: ASCII strings of letters, digits, punctuation, spaces, `\n` and
`\t`, including `""`. Vowels are `aeiouAEIOU`. `y` is not a vowel, which is the usual reading, and the reference
agrees. Non-ASCII text is not tested. Exact `str` compare.

**P068 `pluck`** (222 tests). Input: a `list` of non-negative ints, including `[]` (shown in the examples even
though the constraints say length ≥ 1), lengths up to 10000 and values up to 1e9. Expected: a `list`
`[min_even, first_index]`, or `[]`. Returning a tuple fails.

**P079 `decimal_to_binary`** (125 tests). Input: an int `0 <= d <= 2**100`. Negatives are excluded; the
provided reference loops forever on them. Expected: `'db' + bin(d)[2:] + 'db'`, so 0 gives `'db0db'`. Exact
compare.

**P087 `get_row`** (212 tests). Input: a list of int lists (ragged, possibly empty rows, possibly an empty outer
list) and an int x. Expected: a `list` of `tuple`s `(row, col)`, rows ascending and columns descending within a
row. Lists of lists fail; the statement says tuples.

**P091 `is_bored`** (269 tests). Input: sentences of letter-only words, delimited by `.`, `?` or `!`. Runs such
as `...` and `?!` occur. After a delimiter there may be one space, two spaces or no space (`"Hello.I am"`); a
delimiter is a single character, so a sentence starts right after it. Words beginning with I (`It`, `Is`, `Ice`,
`II`, `Iam`) are included, and so is `I` in the middle of a sentence. Expected: the number of sentences whose
first word is exactly `I`. **Edges avoided:**
* A sentence that consists only of `I`. The provided reference does not count it.
* `I` followed by punctuation, such as `I,`.
* A lowercase `i`.
* Whitespace at the very start of the whole string. The common `re.split(r'[.?!]\s*')` + `s[:2]=='I '`
  solution and the reference disagree there.
* Tabs and newlines.

The result must be an `int`.

**P097 `multiply`** (217 tests). Input: any ints, negative ones and up to about 1e30 included. Expected:
`(abs(a)%10) * (abs(b)%10)`. **Decision: the unit digit of a negative number is the last decimal digit**, so
`multiply(-14, 3) == 12`. This follows the statement and the reference (`str(a)[-1]`), and the docstring example
`multiply(14,-15)` fits it. `a%10` and `abs(a%10)` give 6 for −14 and fail. The result must be an `int`.

**P108 `count_nums`** (217 tests). Input: a `list` of ints, possibly empty, including 0, negatives and big ints.
The signed digit sum negates the first digit only, so -123 gives -1+2+3. Expected: the count of numbers whose
signed digit sum is > 0. `int` compare.

**P117 `select_words`** (235 tests). Input: a string of ASCII letters and spaces, with irregular, leading or
trailing spaces allowed, including `""` and all-space strings. `n >= 1`; `n = 0` is not tested because it is
unclear whether 0 counts as a "natural number". Consonants are letters not in `aeiou`, compared
case-insensitively. **`y` is a consonant**, which the docstring fixes: `"Mary"` has 3. Expected: a `list` of the
matching words in order.

**P122 `add_elements`** (212 tests). Input: `1 <= len(arr) <= 100`, `1 <= k <= len(arr)`. Values come from
0..9, 10..99, 100..99999, -9..-1 and -99999..-100. Expected: the sum of the first k elements with at most two
digits (`abs(v) < 100`). **Edge avoided:** values in -99..-10. The `len(str(v)) <= 2` reading excludes them,
while the digit-count reading and the reference include them. `int` compare.

**P129 `minPath`** (166 tests). Input: an N×N grid holding a permutation of 1..N², with N from 2 to 10, and
`k >= 1` up to 50. The docstring examples and the HumanEval-style examples are included; the invalid
non-permutation grid is not. Expected: the lexicographically smallest walk, which is greedy: start at 1 and
always step to the smallest neighbour. This was checked against brute force on small cases. Exponential search
may time out at k = 50. The result must be a `list` of `int`s.

**P140 `fix_spaces`** (240 tests). Input: printable ASCII with spaces. Some inputs contain `_` and `-`, and
some have leading or trailing space runs. Expected: each run of 3 or more spaces becomes a single `-`, and each
remaining space becomes `_`. A trailing run of 2 spaces therefore becomes `__`, as the statement says. An
implementation that writes a single `_` for it fails. Tabs and newlines are not used. Exact compare.

**P142 `sum_squares`** (214 tests). Input: a `list` of ints, possibly empty, with lengths up to 40 and values
up to ±1e6. Expected: index % 3 == 0 squares the value, otherwise index % 4 == 0 cubes it, and all other values
are added unchanged. `int` compare.

**P148 `bf`** (87 tests). Input: all 64 ordered pairs of the 8 exact planet names, plus invalid names (`Pluto`,
`Sun`, `Moon`, `""`, `Makemake`, …). Expected: a `tuple` of the planets strictly between the two, in order from
the Sun. Equal or adjacent planets and invalid names give `()`. The docstring's `("Venus")` is read as
`("Venus",)`. **Edges avoided:** case variants such as `earth` and whitespace-padded names. Returning a list or a
bare string fails.

**P150 `x_or_y`** (253 tests). Input: `n` from 0 to about 1.0e6, including 0, 1, 2, squares of primes (which
catch `range(2, int(sqrt(n)))` bugs) and large primes. Negative n is **not** tested, since primality of
negatives is a matter of convention. `x` and `y` are ints, plus a few strings. Expected: `x` if n is prime,
otherwise `y`, compared exactly. O(n) trial division is fast enough.
