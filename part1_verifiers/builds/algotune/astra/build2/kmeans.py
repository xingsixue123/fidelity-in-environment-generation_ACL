"""Validate a nondegenerate Lloyd partition and its within-cluster objective."""
import numpy as np
from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem['X'], dtype=float)
        n, d = x.shape
        k = problem['k']
        labels = _numeric(solution)
        if labels.shape != (n,) or labels.dtype.kind not in 'iuf' or not np.isfinite(labels).all():
            return False
        if np.any(labels != np.floor(labels)) or np.any(labels < 0) or np.any(labels >= k):
            return False
        labels = labels.astype(np.intp)
        counts = np.bincount(labels, minlength=k)
        if np.any(counts == 0):
            return False
        centers = np.zeros((k, d))
        np.add.at(centers, labels, x)
        centers /= counts[:, None]
        squared = cdist(x, centers, metric='sqeuclidean')
        assigned = squared[np.arange(n), labels]
        inertia = assigned.sum()
        # sklearn may stop on center movement before exact Lloyd stationarity.
        if np.any(assigned - squared.min(axis=1) > 1e-7 + 1e-4 * max(1.0, inertia/n)):
            return False
        reference = KMeans(n_clusters=k, n_init=1, random_state=42).fit(x)
        return bool(np.isfinite(inertia) and inertia <= reference.inertia_ + 1e-8 + 1e-6 * reference.inertia_)
    except Exception:
        return False
