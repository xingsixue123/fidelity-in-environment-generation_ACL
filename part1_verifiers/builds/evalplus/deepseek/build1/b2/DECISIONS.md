# Grader decisions

## Execution and comparison

- `verify` accepts only the 20 listed task ids and a source string. Any unknown id, missing/non-callable target function, syntax error, top-level exception, function exception, unsupported return value, or timeout is `FAIL`.
- Each submission runs in a fresh `sys.executable -I` subprocess. The parent never imports or `exec`s submitted code. The timeout is 5 seconds for the whole program (including any top-level code and all test calls). The process is started in its own process group and killed on timeout or failure. On Linux, the child also gets a 2 GiB address-space limit, a 6-second CPU limit, and a 16 MiB file-size limit when the platform permits setting them.
- Submitted code may print and may contain helper code. Child stdout/stderr go to `/dev/null`; results are returned over a separate inherited file descriptor, so output cannot corrupt the result.
- Code is limited to 2 MB and serialized results to 2 MB. Exceptionally deep or large outputs fail rather than exhausting the grader.
- Values are compared structurally. Lists and tuples are distinct; dictionary insertion order is ignored. Strings and dictionary keys must have the expected type. Booleans are compared as booleans. Integers and floats may compare equal numerically (`3 == 3.0`), which accommodates both integer and floating forms of an exact result. No approximate floating-point tolerance is needed for these tasks.

## Per-task test domains and interpretations

**P015 (`string_sequence`)** — Non-negative integers `n`, tested from 0 through 100. Expected output is exactly the space-delimited sequence `0..n`.

**P019 (`sort_numbers`)** — Non-empty strings containing number words `zero` through `nine`, separated by single spaces. Sorting is by numeric meaning, not spelling; duplicates are tested.

**P028 (`concatenate`)** — Arbitrary lists of strings, including empty lists, empty strings, multi-character strings, and Unicode-free ordinary text. Expected output is the direct concatenation.

**P035 (`max_element`)** — Non-empty lists of mutually comparable numbers. Integer, floating-point, duplicate, negative, and large-integer cases are used.

**P043 (`pairs_sum_to_zero`)** — Arbitrary integer lists. Two elements means two distinct positions, so `[0, 0]` is `True`; a single zero is not enough. Empty and singleton lists are `False`.

**P047 (`median`)** — Non-empty numeric lists, unsorted or already sorted. For even length the result is the mean of the two central sorted values. The statement's second example is arithmetically inconsistent (`[-10, 4, 6, 1000, 10, 20]` has median 8, not 15.0); the mathematical definition of median is treated as authoritative.

**P053 (`add`)** — Integer pairs including zero, negative values, and large integers. The result is ordinary integer addition.

**P055 (`fib`)** — Non-negative integers, tested through `n = 30`. The sequence starts `F(0) = 0`, `F(1) = 1`; both iterative and exponential-recursive correct implementations fit the time limit.

**P064 (`vowels_count`)** — Non-empty letter words in lower, upper, or mixed case. `a, e, i, o, u` are always counted case-insensitively. `y` or `Y` counts only at the final character. Empty strings are outside the stated “word” domain and are not tested.

**P075 (`is_multiply_prime`)** — Integers below 100, including 0 and negatives. The number must factor into exactly three primes counting multiplicity, so `8 = 2*2*2` and `12 = 2*2*3` are `True`, while products of four primes or of fewer than three primes are `False`.

**P077 (`iscube`)** — Any integers, including zero and negatives, where a negative input can be a cube of a negative integer. Roots are checked by exact integer arithmetic; near-cubes and larger cubes are included.

**P095 (`check_dict_case`)** — Dictionaries including empty, non-string keys, mixed-case keys, and lower/upper keys. Python's `str.islower()` / `str.isupper()` are used after requiring every key to be a string. Thus keys such as `a1`/`b2` satisfy the lower-case test, while a symbols-only key is not separately treated as either case.

**P107 (`even_odd_palindrome`)** — Positive integers `n` from 1 through 1000. The range is inclusive: `1..n`. The returned tuple is `(even_count, odd_count)` in that order.

**P111 (`histogram`)** — Space-separated lowercase letters, plus the explicitly documented empty string. Non-empty tests use single spaces. The result contains every letter tied for the maximum count; empty input returns `{}`.

**P116 (`sort_array`)** — Only non-negative integers, which is the explicit input domain in the prose. Sorting is by ascending binary-popcount and then ascending decimal value. The doctest outputs conflict with the prose (for example, popcount sorting maps `[1,5,2,3,4]` to `[1,2,4,3,5]`), so the prose definition is authoritative. The contradictory negative example is outside the stated non-negative domain and is not tested.

**P121 (`solution`)** — Non-empty integer lists. Positions are zero-based, so the sum uses elements at indices 0, 2, 4, ... that are odd; negative odd elements are included.

**P125 (`split_words`)** — If any whitespace character occurs, use ordinary whitespace splitting. Otherwise, if a comma occurs, split on commas (empty fields are preserved). If neither occurs, count lowercase ASCII letters whose zero-based alphabet position is odd (`b,d,f,...,z`). This is alphabet parity, not string-index parity; uppercase letters and non-letters are ignored.

**P131 (`digits`)** — Positive integers. Multiply the odd decimal digits and ignore even digits (including zero). Return 0 if there is no odd digit.

**P132 (`is_nested`)** — Strings containing only `[` and `]` (the empty string is included and gives `False`). A valid bracket subsequence has a nested pair exactly when it contains `[`, followed later by `[`, followed later by `]`, followed later by `]`; therefore the grader tests for `[[]]` as a subsequence. It does not require the whole input to be balanced.

**P160 (`do_algebra`)** — Valid operator/operand lists satisfying the documented length constraints, with non-negative integer operands. Ordinary Python algebraic precedence and associativity are used, including right-associative `**` and left-associative `//`. Expressions that would divide by zero are not considered valid evaluable inputs.

## Other implementation notes

- Test cases use fixed, deterministic data; no randomness or network access is involved.
- A submission that returns a list where a tuple is required (notably P107) fails, and vice versa, because the return shapes are part of the specification.
- If the grader itself encounters an internal error while handling a submission, `verify` catches it and returns `FAIL` rather than raising.
