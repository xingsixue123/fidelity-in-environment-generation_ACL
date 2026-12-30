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

from sklearn.cluster import KMeans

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
    X, k = np.asarray(problem['X'], dtype=float), problem['k']
    labels = _integer_array(solution)
    if labels.shape != (len(X),) or labels.dtype.kind not in 'iu':
        return False
    if np.any(labels < 0) or np.any(labels >= k):
        return False
    def cost(lab):
        total = 0.0
        for c in np.unique(lab):
            group = X[lab == c]
            total += np.sum((group-group.mean(axis=0))**2)
        return total
    try:
        reference = KMeans(n_clusters=k).fit(X).labels_
    except Exception:
        reference = np.zeros(len(X), dtype=int)
    value, bar = cost(labels), cost(reference)
    return np.isfinite(value) and np.isfinite(bar) and 0.95*value <= bar+1e-5
