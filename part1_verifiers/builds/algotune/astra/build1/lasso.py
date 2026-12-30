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


def is_solution(problem, solution) -> bool:
    try:
        x, y, w = _real(problem["X"]), _real(problem["y"]), _real(solution)
        n, d = x.shape
        if w.shape != (d,) or y.shape != (n,) or n == 0:
            return False
        residual = y - x @ w
        if not np.all(np.isfinite(residual)):
            return False
        alpha = 0.1
        correlation = x.T @ residual / n
        dual_scale = max(1., float(np.max(np.abs(correlation))) / alpha) if d else 1.
        theta = residual / (n * dual_scale)
        primal = float(residual @ residual / (2*n) + alpha * np.abs(w).sum())
        dual = float(y @ theta - n * (theta @ theta) / 2)
        gap = primal - dual
        # The reference sklearn solver stops at tol * ||y||^2 / n.
        tolerance = 1e-10 + 1e-4 * float(y @ y) / n
        return bool(np.isfinite(gap) and -1e-10 <= gap <= tolerance)
    except Exception:
        return False
