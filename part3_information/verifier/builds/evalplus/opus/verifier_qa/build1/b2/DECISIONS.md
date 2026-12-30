# Grader decisions

Deliverables: `verifier.py` (`verify(task_id, code) -> "PASS" | "FAIL"`), its test data
`verifier_tests.json`, and, for reproducibility, `tools/gen_tests.py` (the seeded generator and
reference implementations that produce the data) and `tools/selftest.py` (113 hand-written
correct, wrong, slow and hostile submissions, all graded as intended).

The task owner's answers were followed exactly. Where they left something open, the choice is
marked **(own decision)**.

## Common rules (all tasks)

* **Execution.** The submission is written unchanged to a fresh temporary directory and run by a
  small harness in a separate `sys.executable -B` process. There is no preprocessing: markdown
  fences cause a SyntaxError and an annotation using an un-imported `List` raises NameError, and
  both FAIL (owner Q12). The code is loaded as module `solution`, so `if __name__ == "__main__":`
  blocks do not run **(own decision, same as exec-style harnesses)**. stdin is `/dev/null`;
  stdout and stderr are discarded, so prints are harmless. `PYTHONHASHSEED=0` makes verdicts
  deterministic.
* **Calls.** The entry point is called positionally, once per input, with a fresh copy of the
  arguments, and all inputs run in one process. Any exception (including `SystemExit`), a missing
  or non-callable entry point, an import-time error, or the child dying ends in FAIL. The first
  wrong answer stops the run.
* **Time limits.** Each input gets **4 s** wall time (owner Q4: max(4 s, 4 × reference), and every
  reference is far below 1 s). The clock starts when the previous result arrives. Interpreter
  start-up plus module import get 10 s, and the whole child run is capped at **25 s** so that one
  `verify` call stays near 30 s at most **(own decision)**. Correct solutions with sensible
  complexity, including quadratic ones, take well under 2 s per task.
* **Resources (own decision).** The address space is capped at 4 GiB (or current size + 2 GiB if
  numpy was already loaded), files written by the child at 64 MiB, CPU time at 60 s, and core
  dumps are off. BLAS/OpenMP thread counts are set to 1. The child gets its own session and the
  whole process group is killed at the end.
* **Comparison (owner Q3).** Results are compared with plain Python `==`. An absolute difference
  of up to 1e-6 is also accepted wherever the expected value is a float, including inside
  containers. So `1`/`0` pass for `True`/`False`, `55.0` passes for `55`, numpy scalars and
  `Counter`/`defaultdict`/`OrderedDict`/`namedtuple` pass when they are `==`-equal, and a list
  never equals a tuple (P107).
* **Safe transport (own decision).** Inside the child, each return value is converted to a tagged
  JSON form made only of builtin values: None, bool, int, float, str, list, tuple, dict, complex,
  Fraction and Decimal. Numpy scalars become their `.item()`. Subclasses of builtins become the
  plain builtin value, read through the base-class methods, so an overridden `__eq__`,
  `__iter__` or `items` never takes part in the comparison.
  * The value is sent over a private pipe, not stdout, and compared in the grader process, where
    it can no longer run submission code.
  * Any other object fails: custom classes, always-equal objects, generators and numpy arrays.
    An array would make `==` ambiguous.
* **Adversarial submissions (Q13, own decision; best effort, not a full sandbox).**
  * Expected outputs never leave the grader process; the child only receives the inputs.
  * The child's `sys.path` is the grader's minus the grader directory.
  * A Python audit hook is installed before the submission runs. Its settings are held in
    default arguments, and changes to function `__code__`/`__defaults__`/`__kwdefaults__` are
    blocked, so it cannot be switched off from Python code. It blocks:
    * opening anything inside the grader directory (the data file, `verifier.py`, `tools/`),
      except interpreter or import-path directories that happen to be inside it;
    * opening `/proc/<pid>` entries of other processes;
    * `os.system`, `subprocess`, `fork`, `exec` and `spawn`;
    * `os.kill` and `killpg`;
    * `ctypes` loading of named libraries and all ctypes symbol lookups.
  * If the source mentions numpy, numpy is imported before the hook and the memory limit are set,
    so neither can interfere with its import.
  * Inputs and results that are corrupted, faked or out of order end in FAIL. A faked result can
    only pass if it equals the hidden expected value.

## Per-task decisions

Counts are the number of test inputs. The docstring examples are always included and come first.
Where an example contradicts the owner's answers, the answer wins.

| Task | Valid inputs tested | Expected output / notes |
|---|---|---|
| P015 string_sequence (175) | n = 0..120, 40 random up to 20 000, 8 large up to 1 000 000; never negative (Q21) | `' '.join(map(str, range(n+1)))`; `string_sequence(0) == '0'`. Expected values are recomputed in `verifier.py` (up to 7 MB) instead of being stored. |
| P019 sort_numbers (294) | words zero..nine, single spaces, no leading/trailing spaces; `''` and repeated words included (Q14); up to 400 words | words sorted by value, every copy kept; `'' -> ''`. |
| P028 concatenate (222) | lists of arbitrary str (empty strings, unicode, newlines/tabs), length 0..3000 **(own decision: any str is valid)** | `''.join(strings)`. |
| P035 max_element (445) | non-empty lists: ~200 int lists (incl. all-negative, up to 1500 elements, abs ≤ 1e9), 233 all-float lists, 9 mixed int/float (Q22) | largest element; any `==`-equal value passes (e.g. `float(max)`). |
| P043 pairs_sum_to_zero (390) | int lists, length 0..1000; many with zeros | True iff `l[i] + l[j] == 0` for two different **positions**: `[0, 0] -> True`, `[1, 3, 5, 0] -> False` (Q5). About half are True. |
| P047 median (373) | non-empty lists: ~210 int lists (abs ≤ 1e9), 156 float lists (moderate magnitudes so 1e-6 is meaningful), 6 mixed (Q15) | sorted middle element for odd length; true mean `(a+b)/2` of the two middle elements for even length. The docstring's `15.0` example is wrong; its true median `8.0` is expected. Type does not matter (3.0 passes for 3, 8 passes for 8.0). |
| P053 add (300) | ints up to about ±1e29 and a few bools, e.g. `add(True, True) == 2`; no floats (Q23) | exact `x + y`. |
| P055 fib (94) | n = 0..86, run in descending order after the docstring examples, plus `False`/`True` (Q6, Q16) | `fib(0)=0, fib(1)=1`, `fib(86)=420196140727489673`, `fib(False)=0`, `fib(True)=1`. The float Binet formula and naive recursion FAIL. |
| P064 vowels_count (379) | `''` and plain ASCII-letter words of either case, length 1..2000; ~45 % end in y/Y (Q17) | count of `aeiouAEIOU`, +1 if the last character is `y`/`Y`; `'' -> 0`. |
| P075 is_multiply_prime (152) | a = 1..99 plus 33 values in [-102, 0]; nothing ≥ 100 (Q18) | True iff a ≥ 2 has exactly 3 prime factors counted with multiplicity (8, 12, 18, 20, 45, 98, 99 → True; Q7). 0 and negatives → False. |
| P077 iscube (413) | 0..129, cubes, near-cubes (k³ ± 1, ± 2, ± k), random values up to 1e26, 79 negatives (Q8) | exact answer (integer cube root); negative cubes → True. Checked at generation time: rounding the float cube root of \|a\| is correct on every input; linear scans time out. |
| P095 check_dict_case (290) | non-empty and empty dicts with **string keys only** (Q9 says all tested keys are strings, so the docstring's `8:` key is not tested); keys that are lower/upper/mixed case, digit-only, empty, or contain `_`, `$`, `,` or spaces | False if empty; else True iff all keys `islower()` or all keys `isupper()`. Keys without a cased letter (`'1'`, `''`, `'2019'`) count as neither. All keys are checked, not just the first two. |
| P107 even_odd_palindrome (1008) | n = 1..1000 (all of them) | tuple `(even, odd)` over 1..n inclusive. A list FAILS; a namedtuple passes (`==` to the tuple). |
| P111 histogram (397) | single lowercase letters separated by 1–3 spaces; ~74 % contain double spaces, ~55 % have leading/trailing spaces; `''`; never spaces only (Q24) | dict of the letters with the maximum count; empty tokens ignored; `'' -> {}`. |
| P116 sort_array (292) | non-negative int lists (length 0..1500, values up to 2^40); the only negative input is `[-2,-3,-4,-5,-6]` (Q10) | sort by (number of 1-bits of \|x\|, x): `[1,5,2,3,4] -> [1,2,4,3,5]`, `[1,0,2,3,4] -> [0,1,2,4,3]`, `[-2..-6] -> [-4,-2,-6,-5,-3]` (Q1, Q10). |
| P121 solution (293) | non-empty int lists, including negatives, length 1..2000 **(own decision)** | sum of elements at even indices that are odd (Python parity, so -3 is odd). |
| P125 split_words (436) | 215 texts with whitespace: spaces, including repeated/leading/trailing ones and one-word texts like `' abc '`; 35 of them also contain newlines and always a space too; never tabs or CR (Q11). 100 comma texts without whitespace or empty pieces (Q19). 121 texts with neither, incl. `''`. | whitespace → `txt.split()`; else comma → `txt.split(',')`; else count of characters in `'a'..'z'` with odd alphabet index (b, d, f, …). |
| P131 digits (275) | positive ints 1..1e30, incl. all-even-digit numbers **(own decision)** | product of the odd digits, 0 if there are none. |
| P132 is_nested (432) | bracket strings of length 0..469 (201 longer than 300): random strings, long constructed False strings (`'[][][]…'`, `'[[][][…'`), near misses with one planted nesting; 219 False / 213 True (Q2, Q20) | **contiguous** reading: True iff some substring is a balanced sequence of depth ≥ 2 (`'[][][]'` and `'[[][]['` → False). The reference uses stack matching and was checked against the owner-style quadratic scan on every string up to length 14. |
| P160 do_algebra (396) | 1..10 operators from `+ - * // **`, non-negative operands; inputs that would divide by zero or explode (huge powers) are not generated **(own decision)**; results up to ~1e81 | the value of the Python expression `operand0 op1 operand1 …` with normal precedence (right-associative `**`, `//` and `*` left-to-right). |

## Reproducing / checking

```
python3 tools/gen_tests.py      # rebuilds verifier_tests.json (seeded) and runs reference cross-checks
python3 tools/selftest.py       # grades the hand-written submissions; expects 0 mismatches
python3 verifier.py P132 some_submission.py   # prints the verdict and, on FAIL, the first failing input
```
