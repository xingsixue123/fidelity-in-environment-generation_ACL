# DECISIONS

Deliverable: `verifier.py` with `verify(task_id, code) -> "PASS" | "FAIL"`. No data files are needed: the tests are
generated deterministically (fixed `random.Random` seeds) inside `verifier.py`, and the expected outputs come from
reference implementations in the same file. Python 3.10 was the only interpreter available while developing (the
code avoids anything newer; grading uses 3.12, numpy was not available locally, so numpy scalar handling was tested
with stand-in classes only).

## How a submission is run (all tasks)

* Every `verify` call starts **one** subprocess (`sys.executable`, own session/process group, stdin = /dev/null,
  stdout/stderr silenced, cwd = fresh temp dir, `RLIMIT_AS` 6 GiB, `RLIMIT_FSIZE` 64 MiB, `RLIMIT_CPU` 60 s, BLAS thread
  counts set to 1). The submission is never executed in the grader's process.
* The code is compiled and executed **exactly as submitted**, as the module `submission` (`__name__ == "submission"`, so
  `if __name__ == "__main__":` blocks do not run; the module is registered in `sys.modules` so dataclasses etc. work).
  No import is prepended and no markdown fences are stripped: a missing `from typing import List` (NameError) or a
  fenced answer (SyntaxError) is a FAIL (owner answer 12). `SystemExit` raised at module level is tolerated as long as
  the function got defined; any other exception at import = FAIL. Module level `input()` hits EOF = FAIL.
* The function is looked up by name (see table) and called positionally once per test input, each time with freshly
  built arguments (so in-place mutation never leaks between tests). Only the return value is judged.
* Results travel back over a private pipe as tagged JSON (`bool/int/float/str/list/tuple/dict`), one line per input, each
  line prefixed with a per-call random nonce. `print`, writes to fd 1/2, closing stdout etc. cannot corrupt it.
  Result normalisation happens in the child: numpy scalars -> Python scalars, `Fraction`/`Decimal` -> int/float, subclasses
  of int/float/str/list/tuple/dict (Counter, OrderedDict, namedtuple, numpy.float64, ...) -> the plain base type via the
  base-class methods (so a custom `__eq__`/`__index__`/`__str__` is never consulted). Anything else (custom objects,
  sets, generators, numpy arrays, ...) is a FAIL.
* **Comparison** (parent side, owner answer 3): plain `==` on the decoded values, so 1/0 for True/False, `55.0` for `55`,
  `numpy.int64` for `int` and a `Counter` for a `dict` all pass; a list never equals a tuple (P107 FAILS with a list;
  P116 FAILS with a tuple). If the *expected* value is a float, an absolute difference <= 1e-6 is accepted as well.
  Inside lists/tuples/dicts the same rule is applied element-wise with exact container types.
* **Time limits** (owner answer 4): per input `max(4 s, 4 x reference time)` (the references take milliseconds, so in
  practice 4 s), measured from the previous reply; 8 s for interpreter start + module level code; 25 s hard cap per
  `verify` call. The first wrong/crashing/late result ends the run with FAIL; the process group is killed.
  Tests that punish slow solutions are placed first (so a slow solution fails fast).
* `verify` never raises: unknown ids, non-string code, NUL bytes, lone surrogates, a 5 MB source, a failure to create
  the subprocess ... all return "FAIL".
* Recursion limit, stack size etc. are Python's defaults (not raised): deep-recursion solutions fail on inputs that need it
  (e.g. recursive `string_sequence(1000000)`).

### Adversarial submissions (owner answer 13: my judgement)
Blocked/mitigated: custom `__eq__` objects (rejected by type), stray prints / writes to fd 1 or 2 / closing stdout,
forged "PASS"/result lines (only nonce-prefixed lines on a private fd count; and expected values never exist in the
child, so a forged line would also have to be *correct*), `sys.exit`/`os._exit`/crash/hang/fork (process group
killed, missing results = FAIL), memory bombs (address-space limit), module-level garbage. Not blocked: a submission
that deliberately locates and reads `verifier.py` (same user, same filesystem) can recover the reference solution
and the generator; I did not try to hide the file (no root/sandbox is available). The graded process only ever receives
inputs (never expected outputs), the temp input file is deleted before the submission code runs, and `PWD` is scrubbed.

## Per-task decisions

Test sizes are "about": counts of generated inputs. "Reference" is what the grader computes. Edge cases the statement
allows but the owner did not mention are marked (*).

| id | function | inputs tested | expected / notes |
|----|----------|---------------|------------------|
| P015 | `string_sequence(n)` | n = 0..40, assorted values up to 3000, and 10^4, 10^5, 123456, 5*10^5, 10^6 (83 inputs). n is never negative. | `' '.join(map(str, range(n+1)))`; `string_sequence(0) == '0'`. Recursive solutions die on the big inputs; quadratic string building is still fine in CPython. |
| P019 | `sort_numbers(s)` | `''`, single words, all ten words in random orders, 260 random strings of 1-12 words with repeated words, 12 strings of 50-400 words. Words always separated by single spaces, no leading/trailing space. | words sorted by numeric value, duplicates kept; `''` -> `''`. `split(' ')`-then-index solutions crash on `''` -> FAIL. |
| P028 | `concatenate(strings)` | `[]`, `['']`, 300 random lists of 0-12 strings (letters, digits, spaces, newlines, quotes, backslash, accented/CJK/emoji), 10 lists of 100-500 strings. | `''.join(strings)`; `sum(strings, '')` and `reduce` without initial value (crash on `[]`/strings) -> FAIL. |
| P035 | `max_element(l)` | ~630 non-empty lists: int lists (small, +-10^9, +-10^20, all-negative), ~240 all-float lists, 20 negative-float lists, 40 mixed int/float, 20 lists of 100-480 with the maximum at an end. No empty list, no non-numeric elements. | `max(l)`; float expectations use the 1e-6 tolerance, `==` otherwise (answer 22). |
| P043 | `pairs_sum_to_zero(l)` | ~870 lists: examples, `[0, 0]`, `[0, 0, 0]`, `[1,3,5,0]`, `[]` (*), small random lists over +-2..+-50, lists with exactly one / two zeros, wide random lists, big ints (10^25, 2^70), and 6 lists of ~700 elements (worst case for quadratic code: answer False / True only at the end). | "distinct" = different positions (answer 5): `[0,0]` -> True, a single 0 never pairs with itself. Cubic solutions time out. |
| P047 | `median(l)` | ~510 non-empty lists: ints (+-5 ... +-10^9), 160 float lists, 40 mixed, many duplicates, 14+6 lists of 200-480 elements (sorted/reversed/shuffled). Includes the docstring list `[-10,4,6,1000,10,20]`. | true median: middle element or the exact mean of the two middle elements. The docstring's `15.0` for that list is wrong (true value 8.0, the owner confirmed the true mean is required), so the grader expects 8.0. Type is irrelevant (`3.0` for `3`, `8` for `8.0` pass), floats within 1e-6. |
| P053 | `add(x, y)` | ~430 pairs: small, negative, random magnitudes 1 .. 10^29 of either sign, 64-bit boundaries, 2^53 boundaries, bool arguments (`add(True, True) == 2`). No floats. | `x + y`, exact. float conversions or 64-bit wrap-around FAIL. |
| P055 | `fib(n)` | every n from 0 to 86 (descending, so the exponential recursion dies on the first input), plus `False` and `True`. | `fib(0)=0`, `fib(1)=1`, exact ints, `fib(86)=420196140727489673`. Float Binet fails from n~71; naive recursion exceeds 4 s; memoised/iterative/matrix solutions pass. Nothing above 86 is tested (answer 6), so a solution that is only wrong beyond n=92 (int64 wrap) passes by design. |
| P064 | `vowels_count(s)` | `''`, ~470 ASCII-letter strings (either case, vowel-heavy / consonant-heavy pools, ~35% end in y/Y, lengths 1-50), 6 strings of 200-450 letters. | vowels `aeiouAEIOU` anywhere, plus 1 if the *last* character is `y` or `Y`. No non-letters / non-ASCII are generated (answer 17). |
| P075 | `is_multiply_prime(a)` | every integer from -102 to 99 (202 inputs). | True iff a >= 2 and the number of prime factors **with multiplicity** is exactly 3 (22 True values: 8, 12, 18, 20, 27, 28, 30, 42, 44, 45, 50, 52, 63, 66, 68, 70, 75, 76, 78, 92, 98, 99). 0 and negatives -> False (a solution that loops forever on 0 times out -> FAIL). Nothing >= 100 tested. |
| P077 | `iscube(a)` | ~1370 ints with |a| <= 10^26: all of -300..300, cubes of -70..70 and their +-1 neighbours, ~140 random cubes / near-cubes (c^3 + {0, +-1, +-2, random up to +-c}) with c up to 464158883, random numbers of 1-26 digits, 10^26, 10^24 and its neighbours; ~700 negative. | exact integer test (`icbrt(|a|)^3 == |a|`); `iscube(0)` True; negative cubes True. Linear scans time out (first inputs have a 4.6*10^8 cube root), tolerance-based float tests (`abs(r-round(r)) < eps`) are wrong on c^3+-1 -> FAIL, `a ** (1/3)` on negatives (complex) -> FAIL, rounding the float cube root of |a| and re-cubing -> PASS (still exact at this size). |
| P095 | `check_dict_case(dict)` | ~550 dicts: statement examples, `{}`, keys that are lower/upper (also with digits, underscores, symbols: `first_name`, `or$50,00ange`, `A1`), keys with no cased letter (`'1'`, `'2019'`, `''`, `' '`, `'_'`), title/mixed-case keys, 60 dicts that contain an int key (the statement's own example has the key 8), dicts with 20-40 keys. | `False` for `{}`; `False` if any key is not a `str`; otherwise `all(k.islower())` or `all(k.isupper())` (answer 9: `'1'` and `''` are neither, so `{'p':..,'5':..,'a':..}` -> False; `key == key.lower()` solutions FAIL). |
| P107 | `even_odd_palindrome(n)` | every n from 1 to 1000. | `(evens, odds)` among the palindromes in 1..n **inclusive** (examples: 3 -> (1,2), 12 -> (4,6)); must be a tuple (a list FAILS). |
| P111 | `histogram(test)` | `''`, the statement examples, ' p r', 'h  i j j   k l  m  o o  ', ~420 random strings (single letters from alphabets of 1-26 letters, 1-40 tokens) where most have double/triple spaces and many leading/trailing spaces, 6 strings with 150-250 tokens. Never a string of only spaces. | dict of all letters with the maximal count (ties all returned); empty tokens ignored; `''` -> `{}`; `Counter`/`OrderedDict` results are accepted if equal. |
| P116 | `sort_array(arr)` | `[1,5,2,3,4]`, `[1,0,2,3,4]`, `[]` (*), ~250 random non-negative arrays (values up to 4 ... 2^40, duplicates), 25 arrays with values up to 2^80, 12 arrays of 100-480 elements, plus exactly **one** negative input `[-2,-3,-4,-5,-6]`. | key = (number of 1 bits of `abs(x)`, x): `[1,5,2,3,4] -> [1,2,4,3,5]`, `[1,0,2,3,4] -> [0,1,2,4,3]`, `[-2,-3,-4,-5,-6] -> [-4,-2,-6,-5,-3]` (answers 1 and 10). Plain ascending sort, bit-count-only (stable) sort and two's-complement counting FAIL. Must return the list (an in-place sort returning `None` FAILS). |
| P121 | `solution(lst)` | ~345 non-empty lists: examples, singletons, negative and positive values (owner did not exclude negatives, so odd negatives count: `x % 2 == 1`), big ints, 10 lists of 100-480 elements. | sum of the odd elements at even (0-based) positions. |
| P125 | `split_words(txt)` | ~320 strings that contain whitespace (spaces, repeated/leading/trailing spaces, some `\n`; words may contain commas, which must stay), whitespace-only strings of spaces (`' '`, `'  '`, `'   '`) (*), ~125 comma-separated strings with non-empty pieces and no whitespace, ~310 strings with neither (letters, digits, punctuation, upper case, `''` (*)). Tabs/CR never appear; every string that contains `\n` also contains a space; no empty comma pieces (answers 11, 19). | if any whitespace: `txt.split()` (runs collapse, no empty strings); else if `,` in txt: `txt.split(',')`; else the count of lowercase ASCII letters with odd alphabet index (`abcdef` -> 3, `''` -> 0). `txt.split(' ')` solutions FAIL on repeated/leading/trailing spaces and newlines. |
| P131 | `digits(n)` | n = 1..1500, powers of ten up to 10^30 (+1), ~220 random numbers of 4-30 digits, ~80 numbers made of even digits only (-> 0) or with one odd digit, 20-digit all-9s etc. | product of the odd digits, `0` if there is none (exact big ints). float products / truncating to 18 digits / returning 1 for all-even FAIL. |
| P132 | `is_nested(string)` | ~2960 strings over `[`/`]`: statement examples, `'[][][]'`, `'[[][]['`, `'[][]]'`, `''` (*), every string of length 1..10, ~500 random strings of 11-70, 300 nested-free strings of 11-60, ~66 strings of 300-469 characters (nested-free worst cases, nested pair only at the very end / in the middle, random). Maximum length 469. | **contiguous reading** (answer 2): True iff some contiguous substring is a balanced bracket sequence with depth >= 2 (equivalently some matched pair of the stack matching contains another matched pair). `'[][]]'`, `'[[][]['`, `'[][][]'` -> False; `'[[]][['` -> True. Verified against an independent O(n^2) scan on all strings up to length 14 and 3000 random strings. Subsequence-style solutions FAIL on the nested-free strings with stray brackets; subsequence enumeration times out at the first (469-char) input. A cubic substring scan finishes each input within 4 s and therefore passes (speed is judged per input, not by complexity class). |
| P160 | `do_algebra(operator, operand)` | ~520 expressions: statement example, precedence/associativity probes (`2**3**2`, `10-3-2`, `100//5//2`, `7*2//3`, ...), random expressions with 1-10 operators from `+ - * // **`, operands 0..10^6 (0..6 next to `**`). Division by zero and astronomically large powers are excluded when generating. | value of the Python expression (`eval` semantics: `**` right-assoc and first, then `*`/`//` left-to-right, then `+`/`-` left-to-right). Evaluated with an `ast` walker (no `eval`) in the grader. Left-to-right evaluators, `/` instead of `//` etc. FAIL. |

## Notes on judgement calls
* "Valid inputs" = what the statement allows plus what the owner said is tested; where the owner said an input is *never*
  tested (negative `string_sequence`, whitespace-only `histogram`, tabs in `split_words`, empty `median` list, accented
  `vowels_count`, comma-empties, floats in `add`, ...), the grader does not generate it. The few additional edge cases
  that the statement allows but the owner did not mention (marked (*)) are: `[]` for P043/P116, `''` for P132 and P125,
  whitespace-only strings for P125, and non-`str` keys for P095 (taken from the statement's own example).
* Speed is only enforced through the per-input limit (no complexity analysis). The inputs that are large enough to matter
  are the ones the owner listed (fib up to 86, iscube up to 10^26, is_nested up to 469 chars, string_sequence up to 10^6);
  list-valued tasks stay below ~500 elements so that plain recursion over the list is not penalised.
* A submission is judged only by the function's return value; printing, extra code, helper functions and extra imports are
  all fine.

## Test material (not needed at grading time)
`tests/selftest.py` holds ~170 hand-written correct and deliberately wrong programs (all owner-mentioned traps: plain
sort for P116, `key == key.lower()` for P095, subsequence reading for P132, float Binet / naive recursion for P055,
linear scan / tolerance for P077, `split(' ')` for P019/P125/P111, ...) plus generic hostile programs (hang, crash, sleep,
fake `__eq__`, forged output, fork, memory bomb, exit). `tests/selftest_edge.py` covers output typing rules, harness
robustness and the never-raise guarantee. `tests/crosscheck_refs.py` cross-checks reference implementations. All
programs get the expected verdict; a verify call takes 0.01-1.5 s for correct solutions and at most ~8 s for hangs.
