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

from scipy.spatial import cKDTree
import faiss


def is_solution(problem, solution) -> bool:
    try:
        points, queries = _real(problem["points"]), _real(problem["queries"])
        k = min(int(problem["k"]), len(points))
        indices = _ints(solution["indices"], 0, len(points))
        distances = _real(solution["distances"])
        shape = (len(queries), k)
        if indices.shape != shape or distances.shape != shape or np.any(distances < 0):
            return False
        if k == 0:
            return True
        if np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0):
            return False
        exact = np.linalg.norm(points[indices] - queries[:, None, :], axis=2)
        # Permit float32 nearest-neighbor arithmetic, but require true L2 distances.
        if not _near(distances, exact, rtol=1e-5, atol=2e-6):
            return False
        if points.shape[1] > 12 and len(points) > 1000:
            # Tree pruning becomes ineffective in high dimensions. FAISS uses
            # the same float32 search precision as the supplied solver, while
            # all reported and comparison distances are recomputed in float64.
            index = faiss.IndexFlatL2(points.shape[1])
            index.add(np.ascontiguousarray(points, dtype=np.float32))
            _, nearest = index.search(np.ascontiguousarray(queries, dtype=np.float32), k)
            best = np.sort(np.linalg.norm(points[nearest] - queries[:, None, :], axis=2), axis=1)
        else:
            best, _ = cKDTree(points).query(queries, k=k)
            best = np.asarray(best).reshape(shape)
        # Comparing the distance multiset allows all choices at a tied cutoff.
        return _near(exact, best, rtol=1e-5, atol=2e-6)
    except Exception:
        return False
