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

from scipy.linalg import sqrtm


def _complex(value):
    a = np.asarray(value)
    if a.dtype.kind not in "biufcUSO":
        raise ValueError("invalid complex array")
    a = np.asarray(a, dtype=np.complex128)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite complex number")
    return a


def is_solution(problem, solution) -> bool:
    try:
        a = _complex(problem["matrix"])
        x = _complex(solution["sqrtm"]["X"])
        if x.shape != a.shape or a.ndim != 2 or a.shape[0] != a.shape[1]:
            return False
        if not _norm_close(x @ x, a, rtol=2e-6):
            return False
        # A square-root residual alone also accepts nonprincipal branches.
        expected = np.asarray(sqrtm(a), dtype=np.complex128)
        return _norm_close(x, expected)
    except Exception:
        return False
