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

from scipy.spatial.distance import cdist

def _integer_array(value):
    raw = np.asarray(value)
    if raw.dtype.kind in 'iu':
        return raw
    obj = np.asarray(value, dtype=object)
    if not all((type(v) is int or (type(v) in _SCALARS and isinstance(v, np.integer)))
               and not isinstance(v, (bool, np.bool_)) for v in obj.flat):
        raise ValueError('integer entries required')
    return np.asarray(obj, dtype=np.int64)

@_guard
def is_solution(problem, solution) -> bool:
    P, Q = (np.asarray(problem[key], dtype=float) for key in ('points','queries'))
    k = min(problem['k'],len(P))
    I, D = _integer_array(solution['indices']), _array(solution['distances'])
    if I.shape != (len(Q),k) or D.shape != I.shape or I.dtype.kind not in 'iu':
        return False
    if np.any(I < 0) or np.any(I >= len(P)) or np.any(D < 0) or np.any(np.diff(D,axis=1)<-1e-5):
        return False
    if k > 1 and np.any(np.diff(np.sort(I,axis=1),axis=1)==0):
        return False
    # Block the brute-force oracle so its memory is O(n_points), not O(n_queries*n_points).
    block = max(1, min(128, 1_000_000//max(1,len(P))))
    for start in range(0,len(Q),block):
        stop = min(start+block,len(Q))
        all_dist = cdist(Q[start:stop], P, metric='sqeuclidean')
        chosen = np.take_along_axis(all_dist,I[start:stop],axis=1)
        best = np.sort(np.partition(all_dist,k-1,axis=1)[:,:k],axis=1) if k else all_dist[:,:0]
        if not (np.allclose(D[start:stop],chosen,rtol=1e-4,atol=1e-4)
                and np.allclose(D[start:stop],best,rtol=1e-4,atol=1e-4)):
            return False
    return True
