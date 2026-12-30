"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np
from numbers import Number


def _array(value, shape=None, complex_ok=False, finite=True, bool_ok=False):
    if not isinstance(value, (list, tuple, np.ndarray)):
        raise ValueError("Expected an array")
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError("Masked entries")
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if a.dtype.kind == 'O':
        if any(not isinstance(x, Number) or (isinstance(x, (bool, np.bool_)) and not bool_ok) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in ('biufc' if bool_ok else 'iufc'):
        raise ValueError("Non-numeric array")
    if not complex_ok and np.iscomplexobj(a):
        if np.any(a.imag != 0):
            raise ValueError("Expected real numbers")
        a = a.real
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite entry")
    return a


def _indices(value, shape):
    a = _array(value, shape)
    if np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(np.abs(a) > 2**53):
        raise ValueError("Index out of range")
    return a.astype(np.int64)


def _scalar(value):
    if not isinstance(value, Number) or isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Expected real scalar")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("Nonfinite scalar")
    return value


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
            return bool(_check(problem, solution))
    except Exception:
        return False


from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist


def _check(problem, solution):
    X = np.asarray(problem['X'],dtype=float)
    n,d = X.shape
    k = problem['k']
    labels = _indices(solution,(n,))
    if np.any(labels<0) or np.any(labels>=k):
        return False
    used, inv = np.unique(labels,return_inverse=True)
    # Duplicate samples can make fewer than k nonempty clusters unavoidable.
    if len(used) != min(k,len(np.unique(X,axis=0))):
        return False
    centers = np.zeros((len(used),d))
    np.add.at(centers,inv,X)
    centers /= np.bincount(inv)[:,None]
    cost = np.sum((X-centers[inv])**2)
    excess = 0.0
    for start in range(0,n,1024):
        dist = cdist(X[start:start+1024],centers,'sqeuclidean')
        assigned = dist[np.arange(len(dist)),inv[start:start+len(dist)]]
        excess += np.sum(assigned-dist.min(axis=1))
    if excess > 1e-4*max(1,cost):
        return False
    ref = KMeans(n_clusters=k,random_state=0,n_init=1).fit(X)
    return cost <= ref.inertia_*1.05 + 1e-8
