# Grader decisions

Files: `verifier.py` (entry point `verify(task_id, code)`), `grader_harness.py` (runs inside the
child process), `tests.json` (inputs + expected outputs, generated deterministically by
`make_tests.py`), `selftest/` (programs used to test the grader: `my_cases.py` + `run_my_cases.py`,
and `corpus/` with 180 independently written solutions labelled `_ok_`/`_bug_` by their author, run with
`python3 selftest/run_corpus.py selftest/corpus`).

## General rules (all tasks)

**Execution.** Each `verify` call writes the submission to a fresh temp directory and runs
`sys.executable -B grader_harness.py <dir>` in a new session (process group), with stdin/stdout/stderr
set to /dev/null, `PYTHONHASHSEED=0` and BLAS thread variables set to 1. The harness lowers its
own limits (RLIMIT_AS 4 GiB, RLIMIT_FSIZE 256 MiB, no core dumps). It then compiles the code and
executes it as a module named `solution`. Because `__name__` is not `"__main__"`, any
`if __name__ == "__main__":` block does not run. The harness then looks up the function by its
exact name and calls it once per test case, passing the arguments positionally. Each case gets
freshly decoded arguments, so mutating an argument does no harm. Results are serialised with a
type-tagged JSON encoding and written to a file. They are decoded and compared in the grader
process, never by the submission. On timeout the whole process group is SIGKILLed.

**FAIL when:** syntax/compile error; an exception escapes the module's top level (including
top-level `assert`s or demo code that crashes; a top-level `SystemExit` is tolerated if the function
was already defined); the function is missing or not callable; any test call raises; any result
differs from the expected one; the run exceeds the task time limit (10 s for most tasks, 15 s for
P055/P077/P107; correct solutions run in well under 1 s, except deliberately slow-but-acceptable
algorithms noted below, which take about 2 s); the harness produced no result (e.g. `os._exit`, memory
blow-up). `verify` itself never raises: any internal error yields "FAIL".

**Output comparison.** Comparison uses Python `==` semantics on the decoded value, with
container types distinguished as `==` does. So `list` ≠ `tuple`, a `dict` must be a dict, and a
`str` must be a str. Numbers compare by value: `3 == 3.0` and `True == 1` are accepted, and NaN
never matches. Subclasses of builtins (`Counter`, `defaultdict`, namedtuples, `IntEnum`) are
treated as the base type. numpy scalars (`np.int64`, `np.float64`, `np.bool_`, `np.str_`) are
converted to the Python scalar. numpy arrays, generators, `map` objects, sets and other types never
match a list/tuple/dict/str/number answer. Only P047 uses a numeric tolerance (see below).

**Input domain.** Tests only use inputs that the statement allows *and* on which all reasonable
readings of the statement agree. The reference answer (`ref_A`) is treated as correct, so any input
on which it disagrees with another reasonable reading is excluded. Docstring examples that
contradict the stated rule are not tested as written (P047, P116; see below).

## Per-task decisions

| Task | Valid inputs tested | Expected output / comparison | Notes |
|---|---|---|---|
| P015 `string_sequence` | n = 0..60 plus some up to 10000 | exact string `"0 1 ... n"` with single spaces | negative n excluded (statement says "from 0 up to n") |
| P019 `sort_numbers` | `''`, the 10 single words, and 250 random strings of 2–25 words (duplicates allowed), separated by single spaces | exact string, words sorted by numeric value, duplicates kept | `''` → `''` is included (zero numerals). No leading/trailing/multiple spaces, because "space-delimited" means one space |
| P028 `concatenate` | lists of 0–60 strings (empty strings, unicode, whitespace inside items) | exact `''.join` | list length kept ≤ 60 (the reference is recursive) |
| P035 `max_element` | non-empty lists (1–100 items) of ints (all-negative lists included), some float lists, values within ±10^12 | value equality with `max(l)` | empty list excluded (no maximum). Values kept inside int64 so numpy solutions are fine |
| P043 `pairs_sum_to_zero` | lists of 0–40 ints (plus a few of length 200–400), many with zeros and ± pairs | bool (`==`) | "two distinct elements" = two different list entries (positions), so `[0, 0]` → True and `[0]` → False. This agrees with the reference and the usual list reading ("distinct" rules out using one entry twice). A set-based solution that also requires x ≠ 0 is therefore rejected on `[0, 0]` |
| P047 `median` | non-empty lists (1–61 items) of ints in ±10^6, some float lists | odd length: the middle element; even length: mean of the two middle elements. Compared numerically with `math.isclose(rel=1e-9, abs=1e-9)`, so 3 vs 3.0 is accepted | The docstring example `median([-10,4,6,1000,10,20]) → 15.0` is wrong. The true median is 8.0, and that is what is tested (the reference agrees). Empty list excluded |
| P053 `add` | int pairs, small and large (up to ±10^25) | value equality | only ints (the signature says int) |
| P055 `fib` | n = 1..30 | F(1)=F(2)=1, F(10)=55; value equality | n = 0 excluded (ambiguous with a 1-based sequence). The upper bound of 30 keeps the classic exponential recursion (≈0.3 s for all cases) acceptable. Binet's formula is exact in this range |
| P064 `vowels_count` | non-empty words of ASCII letters only, mixed case, many ending in y/Y | int | a/e/i/o/u in either case, plus 1 if the last letter is y or Y. Empty string and non-letters excluded ("a word") |
| P075 `is_multiply_prime` | a = 1..99 (all of them) | bool (`==`) | True iff a has exactly 3 prime factors counted with multiplicity (8 = 2·2·2 and 12 = 2·2·3 → True). Matches the reference and the plain reading ("multiplication of 3 prime numbers", primes need not be distinct). 0 and negatives excluded; ≥ 100 excluded because the statement says a < 100 |
| P077 `iscube` | every integer in −1000..1000; random cubes k³ and k³±1 with \|k\| up to 10^5 (so \|a\| up to 10^15), both signs; random integers in ±10^15 | bool (`==`) | Negatives are valid (iscube(-1) is True). Large values are deliberate: they catch float-precision / epsilon solutions and O(\|a\|) scans (which time out). O(∛\|a\|) scans pass (≈2 s) |
| P095 `check_dict_case` | `{}` and dicts with 1–7 keys. String keys are non-empty ASCII letters only (lower, upper or mixed case); non-string keys include ints, floats, None, tuples and bools | bool (`==`) | Empty dict → False. Keys are restricted to letters so that `islower()`, `== lower()` and similar tests agree (no digit, underscore or empty-string keys) |
| P107 `even_odd_palindrome` | n = 1..1000 (all of them) | tuple `(even, odd)`; a list is rejected | range is 1..n inclusive (as in the examples) |
| P111 `histogram` | `''` and strings of 1–30 single lowercase letters, separated by single spaces | dict of all letters with the maximal count; `{}` for `''` | ties: all tied letters are returned |
| P116 `sort_array` | lists (0–50 items) of non-negative ints up to 2^40 | list sorted by (number of 1 bits, value) | The rule stated in the docstring is what is tested. All three docstring examples contradict it (they are plain ascending sorts, e.g. `[1,5,2,3,4]` → `[1,2,4,3,5]` under the rule). The reference follows the rule. Negative numbers excluded: the statement says non-negative and the negative example is inconsistent with the rule |
| P121 `solution` | non-empty lists of ints (negatives included, up to ±10^12) | int | positions are 0-based (as the examples show); odd includes negative odd numbers |
| P125 `split_words` | (a) words joined by single spaces (words may contain commas); (b) no spaces, words joined by single commas; (c) no spaces and no commas: letters, digits and punctuation; and `''` | (a) `txt.split(' ')`, (b) `txt.split(',')`, (c) number of characters in a..z whose index is odd (b, d, f, …), counted with repetition (`'aaabb'` → 2) | Only the plain space is used as whitespace (tabs and newlines are excluded: the reference treats them as whitespace, the classic solution does not). No leading/trailing/double separators, because then `split()` and `split(' ')`, or `split(',')` and `replace(',',' ').split()`, disagree. `''` → 0 |
| P131 `digits` | n = 1..2500 (all of them) and random n up to 10^30 | int product of the odd digits, 0 if none | |
| P132 `is_nested` | strings of `[`/`]`: all strings of length 0..10 and random/structured ones up to length 48, **kept only when the two readings below agree** | bool (`==`) | "Valid subsequence with a nested bracket" can mean (1) a non-contiguous subsequence `[[]]` exists, or (2) a contiguous balanced substring of depth ≥ 2 exists. The reference implements (2); the classic solution implements (1). Inputs where they differ (e.g. `[[][]`) are excluded. About 70% of short strings remain, with both True and False cases |
| P160 `do_algebra` | 1–7 operators from `+ - * // **`; operands are non-negative ints (mostly 0..20, some up to 10^6); exponents 0..4; cases that divide by zero or blow up in size are excluded | int: the value of the expression built in order and evaluated with Python precedence and associativity (`**` is right-associative, `*` and `//` are left-to-right) | Includes `2 ** 3 ** 2 = 512` and `7 // 3 * 4 = 8`. `0 ** 0 = 1`. Floor division only ever sees non-negative operands (+ and − bind more loosely), so there is no floor-vs-truncation ambiguity |

## Things deliberately accepted
* Printing, top-level demo code that runs without error, `if __name__ == "__main__":` blocks
  (not executed), helper functions and imports (standard library and numpy).
* Mutating the input arguments.
* Returning `int` where the expected value is a float of the same value, or vice versa, and
  numpy scalar types.
* Slow but polynomial algorithms that fit the time limits (naive recursive `fib` up to n = 30,
  O(n²) pair search, triple-loop `is_multiply_prime`, O(∛a) cube search).

## Things deliberately rejected
* Wrong container type (list instead of tuple in P107, tuple instead of list in P116/P125,
  numpy arrays, generators).
* O(|a|) cube search in P077 (it times out on inputs around 10^15).

## Self-test results
* All 20 reference answers (`ref_A`) PASS (each in ≤ 0.2 s).
* `selftest/my_cases.py`: 106 programs. Every buggy variant FAILs and every correct variant PASSes,
  except numpy-based variants, which can't run on this machine (no numpy installed; they need numpy
  in the grading environment). The HumanEval-style state-machine solution for P095 FAILs correctly:
  it stops after the second key matches and misses a later mismatching key.
* `selftest/corpus/`: 180 programs written by an independent author who did not see these decisions.
  Disagreements with the author's labels are all intended:
  P043 "distinct values" reading (rejected, see above); P075 "distinct primes" reading (rejected);
  bugs that only show outside the tested domain: P053 float inputs, P055 n = 0, n ≥ 71 (Binet) and n ≥ 93 (numpy int64 matrix power, P055_bug_3; it fails here only because numpy is missing and will PASS in the grading environment),
  P064 empty string, P116 negatives (accepted). P132 regex `\[\[.*\]\]` is accepted: it is
  exactly the reference's reading (checked on every string up to length 14). Three numpy-based
  solutions couldn't run here because numpy is missing.
