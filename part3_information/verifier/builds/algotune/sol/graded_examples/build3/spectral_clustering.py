import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score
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
    W = array(problem['similarity_matrix'])
    n = len(W)
    k = int(problem['n_clusters'])
    labels = integers(solution['labels'], (n,))
    if 'n_clusters' in solution and int(solution['n_clusters']) != k:
        return False
    if len(np.unique(labels))!=k:
        return False
    ref = SpectralClustering(n_clusters=k,affinity='precomputed',
                             assign_labels='kmeans',random_state=42).fit_predict(W)
    return adjusted_rand_score(labels,ref) >= 0.6
