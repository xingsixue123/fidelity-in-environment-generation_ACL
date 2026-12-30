# Grading decisions

`verifier.py` exposes `verify(task_id, code)` and returns only `PASS` or `FAIL`.
Each test input is executed in a fresh `sys.executable` subprocess with a
4-second timeout and no retry. The submission is compiled exactly as supplied;
no imports, helpers, or code extraction are added. It runs with a non-`__main__`
module name, so `if __name__ == '__main__':` blocks are not executed. Missing
names, syntax errors, exceptions, missing functions, and non-callable bindings
fail. The final binding of the required name is used.

The grader uses precomputed inputs and expected outputs. Scalar results use
Python `==`; therefore numerically equal values of another scalar type pass.
Lists and tuples must have the exact required container type (including the
`reverse_delete` tuple), while their elements use scalar equality. `None` for
`prod_signs([])` is exact. `truncate_number` uses absolute tolerance `1e-6`.
`find_zero` accepts any finite real result whose stub-style polynomial residual
is at most `1e-4`; it does not require a particular root.

The per-task suites cover the documented examples, empty and boundary cases,
Unicode where relevant, strict date formatting, exact `int` filtering (so
booleans and integer-valued floats are excluded), float-rounding boundaries,
and large algorithmic cases. In particular, `prime_fib` includes `n=12`,
`fibfib` includes `n=102`, `intersection` includes roughly billion-sized prime
lengths, and `is_simple_power` includes large integers and negative bases.
`closest_integer` expectations intentionally convert through `float()` before
rounding away from zero. Collatz inputs include very large integers and a chain deeper than Python's default recursion limit.

Only standard-library modules are used by the grader. Temporary runner files
are created beside the working directory and removed after each input. The
runner suppresses submission stdout/stderr and uses a separate result pipe;
submission code is not executed in the grader process.
