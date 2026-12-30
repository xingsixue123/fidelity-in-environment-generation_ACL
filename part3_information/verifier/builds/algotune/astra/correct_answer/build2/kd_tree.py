"""Self-contained validator for kd_tree."""
from scipy.spatial import cKDTree
import faiss
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        P, Q = _real(problem['points']), _real(problem['queries'])
        k = min(int(problem['k']), len(P))
        ids = _indices(solution['indices'], (len(Q), k))
        distances = _real(solution['distances'], ids.shape)
        if np.any(ids < 0) or np.any(ids >= len(P)) or np.any(distances < 0):
            return False
        if k == 0:
            return True
        if np.any(np.diff(np.sort(ids, axis=1), axis=1) == 0):
            return False
        actual2 = np.sum((P[ids] - Q[:, None, :])**2, axis=2)
        # FAISS computes squared distances in float32, often by subtraction.
        atol2 = 3e-7 * max(1, P.shape[1])
        if P.shape[1] <= 8:
            nearest, _ = cKDTree(P).query(Q, k=list(range(1, k + 1)), workers=1)
            nearest2 = nearest**2
        else:
            index = faiss.IndexFlatL2(P.shape[1])
            index.add(np.ascontiguousarray(P, dtype=np.float32))
            nearest2, _ = index.search(np.ascontiguousarray(Q, dtype=np.float32), k)
        if not _close(actual2, nearest2, rtol=2e-5, atol=atol2):
            return False
        if np.any(np.diff(actual2, axis=1) < -atol2):
            return False
        # One distance convention must hold for the entire result.
        return bool(_close(distances, actual2, rtol=2e-5, atol=atol2)
                    or _close(distances, np.sqrt(actual2), rtol=2e-5, atol=3e-7))
    except Exception:
        return False
