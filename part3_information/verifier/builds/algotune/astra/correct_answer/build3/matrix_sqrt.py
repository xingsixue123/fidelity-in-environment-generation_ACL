"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.linalg import sqrtm


def _complex(value):
    raw = np.asarray(value)
    if raw.dtype.kind not in "biufcUSO":
        raise ValueError("invalid complex array")
    if raw.dtype.kind == "O" and not all(isinstance(x, (int, float, complex, str, np.number)) for x in raw.flat):
        raise ValueError("invalid complex entry")
    a = np.asarray(raw, dtype=np.complex128)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        a = _complex(problem["matrix"])
        x = _complex(solution["sqrtm"]["X"])
        if x.shape != a.shape or not _close(x @ x, a):
            return False
        expected = np.asarray(sqrtm(a), dtype=np.complex128)
        return _close(x, expected)
    except Exception:
        return False
