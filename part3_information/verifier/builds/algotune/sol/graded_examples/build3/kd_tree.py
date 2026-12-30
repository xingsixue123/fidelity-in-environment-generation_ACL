import numpy as np
from scipy.spatial import cKDTree
import functools
from numbers import Number

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def array(x, shape=None, complex_ok=False):
    raw = np.asarray(x)
    if raw.dtype.kind == 'O' and all(isinstance(v, Number) for v in raw.flat):
        pass
    elif raw.dtype.kind not in 'biufc' and not (complex_ok and raw.dtype.kind in 'US'):
        raise ValueError("not numeric")
    a = np.asarray(x, dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite")
    return a

def integers(x, shape=None):
    a = np.asarray(x)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if a.dtype.kind not in 'iu':
        raise ValueError("not integers")
    return a.astype(np.int64)

def _check(points, queries, indices, distances, k, tree):
    I = integers(indices, (len(queries), k))
    D = array(distances, I.shape)
    if np.any((I < 0) | (I >= len(points))) or np.any(D < -1e-7):
        return False
    if any(len(set(row.tolist())) != k for row in I):
        return False
    # FAISS reports squared L2 distances computed in float32.
    actual = np.sum((queries[:, None, :].astype(np.float64)-points[I].astype(np.float64))**2, axis=2)
    if not np.allclose(D, actual, rtol=2e-5, atol=3e-6):
        return False
    if np.any(np.diff(D, axis=1) < -3e-6):
        return False
    nearest, _ = tree.query(queries, k=k)
    cutoff = np.asarray(nearest) ** 2
    if k == 1:
        cutoff = cutoff.reshape(-1, 1)
    return np.all(actual <= cutoff[:, -1, None] + 3e-6)

@safe
def is_solution(problem, solution):
    points = array(problem['points']).astype(np.float32)
    queries = array(problem['queries']).astype(np.float32)
    k = min(problem['k'], len(points))
    tree = cKDTree(points)
    if not _check(points, queries, solution['indices'], solution['distances'], k, tree):
        return False
    if problem.get('distribution') == 'hypercube_shell':
        d = points.shape[1]
        bq = np.vstack([z for j in range(d) for z in (np.zeros(d), np.ones(d))]).astype(np.float32)
        for j in range(d):
            bq[2*j, j] = 0
            bq[2*j+1, j] = 1
        return _check(points, bq, solution['boundary_indices'], solution['boundary_distances'], k, tree)
    return True
