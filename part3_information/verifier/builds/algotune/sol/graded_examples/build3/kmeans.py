import numpy as np
from sklearn.cluster import KMeans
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
    X = array(problem['X'])
    n, d = X.shape
    k = int(problem['k'])
    labels = integers(solution, (n,))
    if np.any((labels < 0) | (labels >= k)) or len(np.unique(labels)) != k:
        return False
    counts = np.bincount(labels, minlength=k)
    centers = np.zeros((k,d))
    np.add.at(centers, labels, X)
    centers /= counts[:,None]
    sqdist = np.sum((X[:,None,:] - centers[None,:,:])**2, axis=2)
    if np.any(sqdist[np.arange(n), labels] > np.min(sqdist, axis=1) + 1e-6):
        return False
    inertia = sqdist[np.arange(n), labels].sum()
    # The benchmark's nonconvex reference is a KMeans fit. Compare against
    # several starts and allow an equally good partition under relabeling.
    target = KMeans(n_clusters=k, n_init=2, random_state=42).fit(X).inertia_
    return inertia <= target * 1.01 + 1e-6
