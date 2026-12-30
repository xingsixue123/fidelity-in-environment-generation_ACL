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

from scipy.linalg import eigh


def is_solution(problem, solution) -> bool:
    try:
        x, v = _real(problem["X"]), _real(solution)
        k = int(problem["n_components"])
        d = x.shape[1]
        if v.shape != (k, d) or not _norm_close(v @ v.T, np.eye(k)):
            return False
        if k == 0:
            return True
        centered = x - x.mean(axis=0)
        cov = centered.T @ centered
        top = eigh(cov, eigvals_only=True, subset_by_index=(d-k, d-1))
        optimum = float(np.maximum(top, 0).sum())
        captured = float(np.sum((centered @ v.T) ** 2))
        return bool(abs(captured - optimum) <= 1e-8 + 1e-6 * optimum)
    except Exception:
        return False
