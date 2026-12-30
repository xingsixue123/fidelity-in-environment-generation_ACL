import numpy as np
from scipy.spatial import ConvexHull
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

@safe
def is_solution(problem, solution):
    points = array(problem['points'])
    n = len(points)
    v = integers(solution['hull_vertices'])
    if v.ndim != 1 or len(v) < 3 or len(set(v.tolist())) != len(v) or np.any((v < 0) | (v >= n)):
        return False
    hp = array(solution['hull_points'], (len(v), 2))
    if not np.allclose(hp, points[v], rtol=0, atol=1e-10):
        return False
    expected = ConvexHull(points).vertices
    if set(v.tolist()) != set(expected.tolist()):
        return False
    # Rotation is arbitrary, but the winding and cyclic adjacency are not.
    e = expected.tolist()
    start = e.index(int(v[0]))
    return v.tolist() == e[start:] + e[:start]
