"""Standalone solution validator for kd_tree."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _indices(value, shape, upper):
    a = _real(value, shape)
    if np.any(a < 0) or np.any(a >= upper) or np.any(a != np.floor(a)):
        raise ValueError("invalid indices")
    return a.astype(np.int64)


from scipy.spatial import cKDTree
import faiss


def is_solution(problem, solution) -> bool:
    try:
        points, queries = np.asarray(problem["points"], float), np.asarray(problem["queries"], float)
        k = min(int(problem["k"]), len(points))
        shape = (len(queries), k)
        indices = _indices(solution["indices"], shape, len(points))
        distances = _real(solution["distances"], shape)
        if np.any(distances < 0):
            return False
        if k == 0:
            return True
        if np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0):
            return False
        delta = points[indices] - queries[:, None, :]
        actual2 = np.einsum("qkd,qkd->qk", delta, delta)
        if points.shape[1] <= 8:
            nearest, _ = cKDTree(points).query(queries, k=list(range(1, k+1)))
            nearest2 = nearest**2
        else:
            index = faiss.IndexFlatL2(points.shape[1])
            index.add(np.ascontiguousarray(points, dtype=np.float32))
            nearest2, _ = index.search(np.ascontiguousarray(queries, dtype=np.float32), k)
        # The supplied implementations use float32 FAISS, including cancellation
        # in ||p||^2 + ||q||^2 - 2 p.q. Account for that absolute roundoff.
        bound = (1e-10 + 4e-7 * (np.sum(queries**2, axis=1) +
                                 np.max(np.sum(points**2, axis=1))))[:, None]
        if np.any(np.abs(actual2 - nearest2) > bound + 1e-6*nearest2):
            return False
        if np.any(np.diff(actual2, axis=1) < -bound):
            return False
        # Description says Euclidean; both provided references say squared L2.
        # Each answer must consistently use one convention, with matched indices.
        squared = np.all(np.abs(distances - actual2) <= bound + 1e-6*actual2)
        euclidean = np.all(np.abs(distances**2 - actual2) <= bound + 2e-6*actual2)
        return bool(squared or euclidean)
    except Exception:
        return False
