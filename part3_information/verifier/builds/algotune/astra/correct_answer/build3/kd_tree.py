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

from scipy.spatial import cKDTree


def is_solution(problem, solution) -> bool:
    try:
        p, q = _array(problem["points"]), _array(problem["queries"])
        k = min(int(problem["k"]), len(p))
        idx = _indices(solution["indices"], (len(q), k))
        distances = _array(solution["distances"], idx.shape)
        if np.any(idx < 0) or np.any(idx >= len(p)) or np.any(distances < 0):
            return False
        if k == 0:
            return True
        if k > 1 and np.any(np.diff(np.sort(idx, axis=1), axis=1) == 0):
            return False
        selected2 = np.sum((p[idx] - q[:, None, :]) ** 2, axis=2)
        best, _ = cKDTree(p).query(q, k=list(range(1, k + 1)), workers=1)
        # FAISS uses float32 dot products and returns squared L2 distances.
        scale = max(1.0, float(np.max(np.abs(p), initial=0)), float(np.max(np.abs(q), initial=0)))
        atol = 1e-6 * p.shape[1] * scale**2
        if not _close(selected2, best**2, rtol=2e-6, atol=atol):
            return False
        if np.any(np.diff(selected2, axis=1) < -atol) or np.any(np.diff(distances, axis=1) < -atol):
            return False
        return bool(_close(distances, selected2, rtol=2e-6, atol=atol)
                    or _close(distances**2, selected2, rtol=4e-6, atol=atol))
    except Exception:
        return False
