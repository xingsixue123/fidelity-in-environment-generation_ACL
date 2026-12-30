"""Validator for the shortest_path_dijkstra task (numpy + scipy reference).

solution = {'distance_matrix': n x n}; entries are numbers, unreachable pairs are None (or inf).  The reference is
scipy.sparse.csgraph.shortest_path(method='D', directed=False) on the CSR graph.  The unreachable pattern must match
exactly and finite entries must satisfy |a - r| <= 1e-8 + 1e-5 |r|.  If the reference itself fails, the only accepted
answer is an empty distance matrix; if it succeeds an empty matrix is rejected.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _reference(problem):
    import scipy.sparse
    import scipy.sparse.csgraph
    try:
        g = scipy.sparse.csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=tuple(problem['shape']))
        d = scipy.sparse.csgraph.shortest_path(csgraph=g, method='D', directed=False)
    except Exception:
        return None
    d = np.asarray(d, dtype=np.float64)
    if d.ndim != 2:
        return None
    return d


def _matrix_with_none(x):
    """Return a float matrix where None -> inf; None if the structure / entry types are invalid."""
    if not _seq(x):
        return None
    a = np.asarray(x) if type(x) is np.ndarray else np.asarray(x, dtype=object) if _has_none(x) else np.asarray(x)
    if a.dtype.kind in 'fiu':
        return a.astype(np.float64)
    if a.dtype == object:
        isnone = np.equal(a, None)
        rest = a[~isnone].tolist()
        if rest:
            r = np.asarray(rest)
            if r.dtype.kind not in 'fiu':
                return None
            r = r.astype(np.float64)
        else:
            r = np.zeros(0)
        out = np.full(a.shape, np.inf)
        out[~isnone] = r
        return out
    return None


def _has_none(x):
    for row in x:
        if row is None:
            return True
        if isinstance(row, (list, tuple)):
            for v in row:
                if v is None:
                    return True
        elif type(row) is np.ndarray and row.dtype == object:
            return True
    return False


def _check(problem, solution):
    if not isinstance(solution, dict):
        return False
    dm = dict.get(solution, 'distance_matrix')
    ref = _reference(problem)
    if ref is None:
        # the reference failed: only an empty matrix is accepted
        return _seq(dm) and len(dm) == 0
    if not _seq(dm):
        return False
    a = _matrix_with_none(dm)
    if a is None or a.shape != ref.shape or a.ndim != 2:
        return False
    if np.any(np.isnan(a)) or np.any(a == -np.inf):
        return False
    fin_a = np.isfinite(a)
    fin_r = np.isfinite(ref)
    if np.any(fin_a != fin_r):
        return False
    x = a[fin_r]
    r = ref[fin_r]
    return bool(np.all(np.abs(x - r) <= 1e-8 + 1e-5 * np.abs(r)))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
