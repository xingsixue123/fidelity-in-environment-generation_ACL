"""Self-contained validator for convex_hull."""
from scipy.spatial import ConvexHull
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
        P = _real(problem['points'])
        ids = _indices(solution['hull_vertices'])
        if ids.ndim != 1 or np.any(ids < 0) or np.any(ids >= len(P)) or len(np.unique(ids)) != len(ids):
            return False
        H = _real(solution['hull_points'], (len(ids), 2))
        if not _close(H, P[ids], rtol=1e-8, atol=1e-9):
            return False
        ref = ConvexHull(P).vertices
        if len(ids) != len(ref):
            return False
        # Compare coordinates to allow alternate indices of identical points.
        expected = P[ref]
        starts = np.flatnonzero(np.all(expected == P[ids[0]], axis=1))
        return bool(any(np.array_equal(P[ids], np.roll(expected, -int(s), axis=0)) for s in starts))
    except Exception:
        return False
