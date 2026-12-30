"""Numerical solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from scipy.optimize import linear_sum_assignment


def is_solution(problem, solution) -> bool:
    try:
        raw = np.asarray(solution)
        if raw.dtype.kind == "O":
            from numbers import Number
            if not all(isinstance(x, Number) for x in raw.flat):
                return False
        elif raw.dtype.kind not in "biufc":
            return False
        roots = np.asarray(raw, dtype=np.complex128)
        expected = np.roots(problem).astype(np.complex128)
        if roots.shape != expected.shape or not np.all(np.isfinite(roots)):
            return False
        for a, b in zip(roots[:-1], roots[1:]):
            tolerance = 1e-8 + 1e-6 * max(abs(a), abs(b))
            if b.real - a.real > tolerance:
                return False
            # At a numerical tie in the real part, imaginary parts descend.
            if abs(a.real-b.real) <= 64*np.finfo(float).eps*max(1.,abs(a),abs(b)) and b.imag-a.imag > tolerance:
                return False
        if len(roots) == 0:
            return True
        allowed = np.abs(roots[:, None] - expected[None, :]) <= (1e-8 + 1e-6*np.abs(expected))[None, :]
        rows, cols = linear_sum_assignment(~allowed)
        return bool(np.all(allowed[rows, cols]))
    except Exception:
        return False
