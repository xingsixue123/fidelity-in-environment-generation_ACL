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



def is_solution(problem, solution) -> bool:
    try:
        x, y = _array(problem["X"]), _array(problem["y"])
        n, d = x.shape
        w = _array(solution, (d,))
        alpha = 0.1
        r = y - x @ w
        primal = r @ r / (2 * n) + alpha * np.abs(w).sum()
        theta = r / n
        violation = np.max(np.abs(x.T @ theta), initial=0)
        theta = theta * min(1.0, alpha / violation) if violation else theta
        dual = y @ theta - 0.5 * n * (theta @ theta)
        gap = primal - dual
        tolerance = 1e-8 + 1e-4 * (y @ y) / n
        return bool(np.isfinite(primal) and np.isfinite(dual) and -1e-8 <= gap <= tolerance)
    except Exception:
        return False
