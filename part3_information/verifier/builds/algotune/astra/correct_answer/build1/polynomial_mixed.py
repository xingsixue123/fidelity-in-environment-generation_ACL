"""Standalone solution validator for polynomial_mixed."""

import numpy as np
from numbers import Real


from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        raw = np.asarray(solution)
        if raw.dtype.kind == "O":
            if any(not isinstance(x, (Real, complex, np.number)) or
                   isinstance(x, (bool, np.bool_)) for x in raw.flat):
                return False
        elif raw.dtype.kind not in "iufc":
            return False
        roots = raw.astype(np.complex128)
        target = np.roots(np.asarray(problem, dtype=float)).astype(np.complex128)
        if roots.shape != target.shape or not np.all(np.isfinite(roots)):
            return False
        for a, b in zip(roots[:-1], roots[1:]):
            tol = 1e-8 + 1e-6*max(abs(a.real), abs(b.real))
            if b.real > a.real + tol:
                return False
            if abs(b.real-a.real) <= 1e-12*max(1, abs(a.real), abs(b.real)):
                if b.imag > a.imag + 1e-8 + 1e-6*max(abs(a.imag), abs(b.imag)):
                    return False
        # A bijection checks multiplicity; testing p(root) alone does not.
        allowed = np.abs(roots[:, None] - target[None, :]) <= (1e-8 + 1e-6*np.abs(target))[None, :]
        row, col = linear_sum_assignment(~allowed)
        return bool(np.all(allowed[row, col]))
    except Exception:
        return False
