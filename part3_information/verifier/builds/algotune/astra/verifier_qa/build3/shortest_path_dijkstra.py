"""Standalone solution validator; see DECISIONS.md for the acceptance contract."""
import numpy as np

# Only materialized, ordinary data may enter NumPy conversion. In particular,
# do not execute a submitted object's __array__, __float__, or iterator hooks.
_SCALARS = {int, float, complex, bool, str, bytes, type(None)}
_SCALARS.update(t for t in np.sctypeDict.values() if isinstance(t, type))

def _plain(x):
    t = type(x)
    if t in _SCALARS:
        return True
    if t is np.ndarray:
        return x.dtype.kind in 'biufcUS' or (x.dtype.kind == 'O' and all(_plain(v) for v in x.flat))
    if t in (list, tuple):
        return all(_plain(v) for v in x)
    if t is dict:
        return all(type(k) is str and _plain(v) for k, v in x.items())
    return False

def _array(x, *, complex_ok=False, nonfinite=False):
    a = np.asarray(x)
    if a.dtype.kind == 'O':
        allowed = (int, float, bool, complex) if complex_ok else (int, float, bool)
        if not all(type(v) in allowed or (type(v) in _SCALARS and isinstance(v, np.number)
                   and (complex_ok or not np.iscomplexobj(v))) for v in a.flat):
            raise ValueError('non-numeric entries')
    elif a.dtype.kind not in ('biufcUS' if complex_ok else 'biuf'):
        raise ValueError('non-numeric entries')
    a = np.asarray(a, dtype=complex if complex_ok else float)
    if not nonfinite and not np.isfinite(a).all():
        raise ValueError('non-finite entries')
    return a

def _guard(check):
    def is_solution(problem, solution) -> bool:
        try:
            if not _plain(solution):
                return False
            with np.errstate(all='ignore'):
                return bool(check(problem, solution))
        except Exception:
            return False
    return is_solution

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

@_guard
def is_solution(problem, solution) -> bool:
    raw = solution['distance_matrix']
    try:
        graph = csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
        reference = shortest_path(graph, method='D', directed=False)
    except Exception:
        return type(raw) is list and len(raw)==0
    obj = np.asarray(raw, dtype=object)
    if obj.shape != reference.shape:
        return False
    # Only None or positive infinity denotes an unreachable pair.
    values = np.empty(obj.shape,dtype=float)
    for index, v in np.ndenumerate(obj):
        if v is None:
            values[index] = np.inf
        elif type(v) in _SCALARS and isinstance(v,(int,float,np.integer,np.floating)):
            values[index] = v
        else:
            return False
    finite = np.isfinite(reference)
    return (np.array_equal(np.isfinite(values),finite)
            and np.all(np.isposinf(values[~finite]))
            and np.allclose(values[finite],reference[finite],rtol=1e-5,atol=1e-8))
